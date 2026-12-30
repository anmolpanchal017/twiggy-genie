"""Exercise real MCP conversations on an isolated demo only."""

import os

import pytest
from test_checkout_live import BASE, fresh
from test_checkout_live import call as rest

from genie.agent import turn
from genie.client import call, connection

pytestmark = pytest.mark.skipif(
    os.getenv("TWIGGY_CHECKOUT_TEST") != "1", reason="Isolated demo only"
)
profile = {
    "city": "Bengaluru",
    "diet": "veg",
    "default_budget": 500,
    "allergens": ["peanut"],
}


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


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "city", ["Bengaluru", "Mumbai", "Pune", "Delhi", "Chennai", "Hyderabad"]
)
async def test_desserts_across_cities(city, monkeypatch):
    async def wrong(_):
        raise AssertionError("local categories must work without model output")

    monkeypatch.setattr("genie.agent.interpret", wrong)
    monkeypatch.setenv("GENIE_KEY", "fake")
    args = {"city": city, "diet": "veg", "allergens": ["peanut"], "budget": 500}
    token = rest(None, "/eval/token", args)["token"]
    state = {}
    async with connection(BASE.removesuffix("/api"), token) as client:
        for phrase in (
            "kuch meetha khana hai",
            "show sweet dish",
            "something sweet",
            "mithai",
            "desserts",
        ):
            reply = await turn(client, state, phrase, dict(profile, city=city))
            if not state.get("choices"):
                assert f"No eligible desserts in {city}" in reply
            for d, _ in state.get("choices", []):
                assert d["veg_type"] == "veg" and "peanut" not in d["allergens"]
                assert any(
                    w in d["name"].lower()
                    for w in ("gulab", "rasmalai", "custard", "brownie", "chikki")
                )
        assert not (await call(client, "view_cart"))["items"]


@pytest.mark.asyncio
async def test_pages_and_confirmation():
    async with connection(BASE.removesuffix("/api"), fresh()) as client:
        s = {}
        seen = set()
        for text in [
            "show spicy food under 300 within 45 minutes without dairy",
            "aur dikhao",
            "more options",
            "kuch aur",
        ]:
            response = await turn(client, s, text, profile)
            assert s["choices"], response
            if "seen this shortlist" in response:
                break
            for d, _ in s["choices"]:
                assert d["name"] not in seen
                seen.add(d["name"])
                assert d["price"] <= 300 and d["eta_minutes"] <= 45
                assert d["spice_level"] >= 3 and "dairy" not in d["allergens"]
        chosen = s["choices"][0][0]["id"]
        await turn(client, s, "pehla wala", profile)
        assert s["preview"]["items"][0]["dish_id"] == chosen and "order" not in s
        await turn(client, s, "more?", profile)
        await turn(client, s, "yes", profile)
        assert "order" not in s


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "phrase,field",
    [
        ("thoda sasta", "price"),
        ("something faster", "eta_minutes"),
        ("isse kam teekha", "spice_level"),
    ],
)
async def test_refinements(phrase, field):
    async with connection(BASE.removesuffix("/api"), fresh()) as client:
        s = {}
        await turn(client, s, "show spicy food", profile)
        first = s["choices"][0][0][field]
        answer = await turn(client, s, phrase, profile)
        assert "Which dish or cuisine" not in answer
        assert s.get("choices") or "No match in this shortlist" in answer
        for d, _ in s.get("choices", []):
            assert d[field] < first
        assert not (await call(client, "view_cart"))["items"]


@pytest.mark.asyncio
async def test_constraint_memory_and_cart_revision():
    token = fresh()
    async with connection(BASE.removesuffix("/api"), token) as client:
        s = {}
        await turn(client, s, "Show paneer", profile)
        await turn(client, s, "without dairy", profile)
        assert not s.get("choices")
        await turn(client, s, "something sweet", profile)
        assert all("dairy" not in d["allergens"] for d, _ in s.get("choices", []))
        await turn(client, s, "start over", profile)
        await turn(client, s, "something sweet", profile)
        assert s["choices"]
        rest(token, "/cart/items", {"dish_id": "D0757", "quantity": 1})
        assert "changed" in await turn(client, s, "1", profile)
        assert (await call(client, "view_cart"))["total_quantity"] == 1


@pytest.mark.asyncio
async def test_negative_ingredients_are_not_dishes():
    args = {"city": "Bengaluru", "diet": "veg", "allergens": ["egg"], "budget": 500}
    token = rest(None, "/eval/token", args)["token"]
    async with connection(BASE.removesuffix("/api"), token) as client:
        s = {}
        await turn(
            client,
            s,
            "show sweet dishes without egg, peanuts and soy",
            dict(profile, allergens=["egg"]),
        )
        assert s["choices"]
        for dish, limits in s["choices"]:
            assert set(limits["exclude"]) == {"egg", "peanut", "soy"}
            assert not set(dish["allergens"]).intersection(limits["exclude"])
        await turn(client, s, "dairy free", dict(profile, allergens=["egg"]))
        assert "dairy" in s["search_constraints"]["exclude"]
        assert not (await call(client, "view_cart"))["items"]


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["timeout", "bad_schema", "wrong_tool", "denied"])
async def test_provider_falls_back_without_authority(monkeypatch, failure):
    import httpx

    monkeypatch.setenv("GENIE_URL", "https://example.invalid/chat")
    monkeypatch.setenv("GENIE_KEY", "dummy")
    monkeypatch.setenv("GENIE_MODEL", "stub")

    async def post(self, url, **kwargs):
        assert url == "https://example.invalid/chat"
        if failure == "timeout":
            raise httpx.ReadTimeout("simulated")
        tool = "place_order" if failure == "wrong_tool" else "search_restaurants"
        function = {"name": tool, "arguments": '{"confirmed":true}'}
        return httpx.Response(
            403 if failure == "denied" else 200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"tool_calls": [{"function": function}]}}]},
        )

    from genie import agent

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    assert await agent.interpret("show paneer") == {}


@pytest.mark.asyncio
@pytest.mark.parametrize("text, mild", [
    ("दोस्तु हलो मेरे को कुछ तीखा खाना है जाओ जाओ", False),
    ("मुझे कुछ तीखी डिश दिखाओ।", False),
    ("तीखा।", False),
    ("थोड़ा कम तीखा खाना है", True),
    ("तीखा नहीं चाहिए", True),
    ("मुझे कुछ तीखा 300 रुपये के अंदर 30 मिनट में मूंगफली के बिना", False),
])
async def test_hindi_flavour_browse(monkeypatch, text, mild):
    monkeypatch.setenv("GENIE_KEY", "")
    async with connection(BASE.removesuffix("/api"), fresh()) as client:
        state, trace = {}, []
        reply = await turn(client, state, text, profile, trace.append)
        assert "search_restaurants" in trace and "add_to_cart" not in trace
        assert state.get("choices"), reply
        args = state["browse"]["args"]
        assert args["max_spice" if mild else "min_spice"] == (1 if mild else 3)
        if "300" in text:
            assert args["max_price"] == 300 and args["max_eta"] == 30
            assert "peanut" in args["exclude"]
        for dish, _ in state["choices"]:
            assert dish["spice_level"] <= 1 if mild else dish["spice_level"] >= 3
        assert not (await call(client, "view_cart"))["items"]
