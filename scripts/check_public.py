"""Check the public contract without placing an order. Creates one fresh evaluator."""
import asyncio
import sys
import httpx
from genie.client import call, connection

EXPECTED = {
    "search_restaurants", "get_menu", "view_cart", "add_to_cart",
    "preview_order", "place_order", "track_order", "cancel_order",
}

async def check(origin):
    origin = origin.rstrip("/")
    if not origin.startswith("https://") and not origin.startswith("http://127.0.0.1:"):
        raise SystemExit("Use an HTTPS origin or local loopback port.")
    async with httpx.AsyncClient(timeout=90, trust_env=False) as client:
        result = await client.post(origin + "/api/eval/token", json={
            "diet":"veg", "allergens":["peanut"], "city":"Bengaluru", "budget":500
        })
        result.raise_for_status()
        token = result.json()["token"]
        assert token and "set-cookie" not in result.headers
        assert (await client.post(origin + "/mcp")).status_code == 401
    async with connection(origin, token) as session:
        tools = (await session.list_tools()).tools
        assert {t.name for t in tools} == EXPECTED
        assert all(t.inputSchema and t.outputSchema for t in tools)
        assert not (await call(session, "view_cart"))["items"]
        rows = await call(session, "search_restaurants", max_price=300)
        assert rows["restaurants"]
        first = rows["restaurants"][0]
        menu = await call(session, "get_menu", restaurant_id=first["id"])
        assert menu["is_open"]
    print("PASS JSON token, anonymous rejection, 8 typed MCP tools, cart, search and menu")

if __name__ == "__main__":
    asyncio.run(check(sys.argv[1]))
