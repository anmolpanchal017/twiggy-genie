"""Read-only guest browsing and authenticated, session-bound Genie conversations."""

import asyncio
import json
import os
import time
from collections import OrderedDict
from types import SimpleNamespace
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from backend.app.api.dependencies import get_current_user
from backend.app.api.routes.tracking import recent_orders
from backend.app.api.routes.groups import favourites
from backend.app.schemas.profile import City
from backend.app.services import catalog_service
from backend.app.services.evaluation_service import CITY_COORDINATES
from backend.app.services.profile_service import get_profile
from genie.agent import turn
from genie.client import connection
from genie.voice import transcribe, voice_key

router = APIRouter(prefix="/api/web", tags=["Genie"])
threads = OrderedDict()
active = set()


def guest(city):
    lat, lng = CITY_COORDINATES[city]
    return SimpleNamespace(
        city=city,
        lat=lat,
        lng=lng,
        diet="nonveg",
        allergens=[],
        default_budget=100000,
        address=city,
    )


@router.get("/browse")
def browse(
    city: City,
    cuisine: str | None = None,
    query: str | None = None,
    veg_only: bool = False,
    max_price: int | None = None,
    max_eta: int | None = None,
    min_spice: int | None = None,
):
    return catalog_service.search_restaurants(
        None,
        guest=guest(city),
        cuisine=cuisine,
        query=query,
        veg_only=veg_only,
        max_price=max_price,
        max_eta=max_eta,
        min_spice=min_spice,
    )


@router.get("/browse/{restaurant_id}")
def browse_menu(restaurant_id: str, city: City):
    return catalog_service.get_menu(None, restaurant_id, guest=guest(city))


class Message(BaseModel):
    thread: UUID
    text: str = Field(min_length=1, max_length=600)


@router.post("/chat")
async def chat(body: Message, user=Depends(get_current_user)):
    key = (user.id, body.thread)
    now = time.monotonic()
    while threads and (
        len(threads) > 1024 or next(iter(threads.values()))[0] < now - 1800
    ):
        threads.popitem(last=False)
    if key in active:
        raise HTTPException(409, "Please wait for the current reply.")
    active.add(key)
    state = threads.pop(key, (now, {}))[1]
    queue = asyncio.Queue()

    def emit(name):
        queue.put_nowait({"tool": name})

    async def run():
        try:
            profile = (await run_in_threadpool(get_profile, user)).model_dump(
                mode="json"
            )
            if state.get("_profile") != profile["updated_at"]:
                state.clear()
                state["_profile"] = profile["updated_at"]
            if body.text.lower().strip() in {
                "my usual",
                "order again",
                "usual",
                "wahi phir se",
                "mera usual",
                "repeat last order",
            }:
                history = await run_in_threadpool(recent_orders, user)
                state["recent"] = next(
                    (str(o.order_id) for o in history if o.status != "CANCELLED"), None
                )
            if body.text.lower().strip(" .!?") in {
                "my favourites",
                "my favorites",
                "meri pasand",
            }:
                state["frequent"] = await run_in_threadpool(favourites, user)
            base = os.getenv(
                "GENIE_MCP_BASE", "http://127.0.0.1:" + os.getenv("PORT", "8000")
            )
            async with connection(base, user.access_token) as session:
                reply = await turn(session, state, body.text, profile, emit)
            for word in state.get("card_intro", reply).split(" "):
                queue.put_nowait({"chunk": word + " "})
                await asyncio.sleep(0.012)
            queue.put_nowait(
                {
                    "done": True,
                    "spoken": reply if state.get("card_intro") else None,
                    "preview": bool(state.get("preview")),
                    "extra": bool(state.get("challenge")),
                    "order": state.get("order"),
                    "alternatives": state.get("alternatives", []),
                    "has_more": bool(state.get("has_more") and state.get("choices")),
                    "choices": [
                        dict(d, quantity=limits.get("quantity", 1))
                        for d, limits in state.get("choices", [])
                    ],
                    "summary": {
                        k: v
                        for k, v in (state.get("preview") or {}).items()
                        if k
                        in {
                            "items",
                            "total_amount",
                            "expires_at",
                            "eta_minutes",
                            "restaurant_name",
                            "delivery_address",
                            "cart_version",
                        }
                    },
                }
            )
            threads[key] = (time.monotonic(), state)
        except Exception:
            queue.put_nowait(
                {
                    "error": "Connection interrupted. Check your cart and orders before retrying."
                }
            )
        finally:
            queue.put_nowait(None)

    async def stream():
        job = asyncio.create_task(run())
        try:
            while (event := await queue.get()) is not None:
                yield json.dumps(event) + "\n"
        finally:
            job.cancel()
            await asyncio.gather(job, return_exceptions=True)
            active.discard(key)

    return StreamingResponse(
        stream(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@router.post("/voice")
async def voice(request: Request, user=Depends(get_current_user)):
    if not voice_key():
        raise HTTPException(503, "Configure Groq on the API to enable voice.")
    audio = bytearray()
    async for part in request.stream():
        if len(audio) + len(part) > 4000000:
            raise HTTPException(413, "Please record a shorter request.")
        audio.extend(part)
    if not audio.startswith(b"RIFF"):
        raise HTTPException(400, "WAV recording required.")
    try:
        return {"text": await run_in_threadpool(transcribe, bytes(audio))}
    except Exception:
        raise HTTPException(
            502, "Could not transcribe this recording. Try typing instead."
        )


@router.get("/orders/{order_id}/events")
async def events(order_id: UUID, user=Depends(get_current_user)):
    """Owner-scoped order stream. Reuse the normal lifecycle and authorization checks."""
    from backend.app.api.routes.tracking import progress

    initial = await run_in_threadpool(progress, user, order_id)

    async def changes():
        current = initial
        previous = None
        for _ in range(45):
            if current.status != previous:
                yield f"data: {current.model_dump_json()}\n\n"
                previous = current.status
            else:
                yield ": heartbeat\n\n"
            if current.status in ("CANCELLED", "DELIVERED"):
                return
            await asyncio.sleep(5)
            current = await run_in_threadpool(progress, user, order_id)

    return StreamingResponse(
        changes(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store, no-transform", "X-Accel-Buffering": "no"},
    )
