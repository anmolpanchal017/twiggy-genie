"""Exercise real MCP conversations on an isolated demo only."""

import os
import pytest
from genie.agent import turn
from genie.client import connection, call
from test_checkout_live import BASE, fresh, call as rest

pytestmark = pytest.mark.skipif(
    os.getenv("TWIGGY_CHECKOUT_TEST") != "1", reason="Isolated demo only"
)
profile = dict(city="Bengaluru", diet="veg", default_budget=500, allergens=["peanut"])


@pytest.mark.asyncio
async def test_screenshot(monkeypatch):
    monkeypatch.setenv("GENIE_KEY", "")
    async with connection(BASE.removesuffix("/api"), fresh()) as client:
        state = {}
        failures = []
        seen = set()
        for text in ("Show spicy food", "more?", "something sweet", "show sweet dish"):
            answer = await turn(client, state, text, profile)
            names = {d["name"] for d, _ in state.get("choices", [])}
            if not names:
                failures.append((text, answer))
            if text == "more?":
                assert names.isdisjoint(seen)
            if "sweet" in text:
                assert all(
                    n.lower().startswith(
                        (
                            "fruit custard",
                            "rasmalai",
                            "gulab jamun",
                            "peanut chikki",
                            "chocolate brownie",
                        )
                    )
                    for n in names
                )
            seen.update(names)
        assert not failures
        assert not (await call(client, "view_cart"))["items"]
