import os

import pytest
from test_checkout_live import BASE, fresh

from genie import agent
from genie.client import call, connection

PROFILE = {
    "city": "Bengaluru",
    "default_budget": 500,
    "diet": "nonveg",
    "allergens": [],
}


@pytest.fixture
def reads(monkeypatch):
    searches = []

    async def fake(client, name, **args):
        if name == "view_cart":
            return {"items": [], "total_amount": 0}
        assert name == "search_restaurants", name
        searches.append(args)
        dish = {
            "id": "D1",
            "restaurant_id": "R1",
            "name": "Test",
            "price": 100,
            "spice_level": args.get("min_spice", 1),
            "eta_minutes": 12,
            "allergens": [],
        }
        return {"restaurants": [{"id": "R1", "matches": [dish]}]}

    monkeypatch.delenv("GENIE_KEY", raising=False)
    monkeypatch.setattr(agent, "call", fake)
    return searches


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "text, expected",
    [
        ("mujhe kuch tikha khana hai", {"min_spice": 3}),
        ("tikha nhi chahiye", {"max_spice": 1}),
        ("tikha kam chahiye", {"max_spice": 1}),
        ("show something non-spicy", {"max_spice": 1}),
        ("no spice please", {"max_spice": 1}),
        ("मुझे कुछ मीठा खाना है", {"query": "desserts"}),
        ("मुझे नाश्ता दिखाओ", {"query": "snacks"}),
        ("दूध के बिना पनीर दिखाओ", {"query": "paneer", "exclude": ["dairy"]}),
        ("मुझे तीखा दिखाओ मूंगफली से एलर्जी है", {"min_spice": 3, "exclude": ["peanut"]}),
        (
            "spicy food under ₹300 in 30 min",
            {"min_spice": 3, "max_price": 300, "max_eta": 30},
        ),
        ("300 se kam me tikha dikhao", {"min_spice": 3, "max_price": 300}),
        ("show spicy ₹200", {"max_price": 200}),
        ("kya paneer hai", {"query": "paneer"}),
        ("only vegetarian", {"veg_only": True}),
        ("mujhe spicy khana hai lekin peanut se allergy hai", {"exclude": ["peanut"]}),
        (
            "show veg biryani without peanuts and milk",
            {"veg_only": True, "exclude": ["dairy", "peanut"]},
        ),
    ],
)
async def test_browse_only(reads, text, expected):
    state = {}
    reply = await agent.turn(None, state, text, PROFILE)
    assert len(reads) == 1 and state.get("choices"), reply
    assert expected.items() <= reads[0].items()
    assert not {"min_spice", "max_spice"} <= reads[0].keys()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "text",
    [
        "paneer mat add karna",
        "don't order paneer",
        "no chicken please",
        "पनीर मत डालना",
        "do not make it two",
        "paneer nahi chahiye",
    ],
)
async def test_refusal_invalidates_preview(reads, text):
    state = {"preview": {"confirmation_id": "old"}}
    await agent.turn(None, state, text, PROFILE)
    assert "preview" not in state
    await agent.turn(None, state, "yes", PROFILE)
    assert not reads


@pytest.mark.skipif(os.getenv("TWIGGY_CHECKOUT_TEST") != "1", reason="Local demo only")
@pytest.mark.asyncio
async def test_live_refinement():
    profile = dict(PROFILE, diet="veg", allergens=["peanut"])
    async with connection(BASE.removesuffix("/api"), fresh()) as client:
        state = {}
        await agent.turn(
            client, state, "show spicy food under ₹350 without milk", profile
        )
        original = state["choices"][0][0]
        trace = []
        await agent.turn(
            client, state, "aur koi sasta option hai kya", profile, trace.append
        )
        assert "search_restaurants" in trace
        for dish, _ in state.get("choices", []):
            assert dish["price"] < original["price"] <= 350
            assert dish["spice_level"] >= 3
            assert not set(dish["allergens"]) & {"peanut", "dairy"}
        for text in ["मुझे कुछ मीठा खाना है", "मुझे नाश्ता दिखाओ", "tikha nhi chahiye"]:
            state = {}
            reply = await agent.turn(client, state, text, profile)
            assert state.get("choices"), reply
            if text.startswith("tikha"):
                assert all(d["spice_level"] <= 1 for d, _ in state["choices"])
        assert not (await call(client, "view_cart"))["items"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "text", ["show less spicy options", "kam teekha dikhao", "less spicy please"]
)
async def test_milder_with_cart_is_read_only(monkeypatch, text):
    calls = []

    async def fake(client, name, **args):
        calls.append(name)
        if name == "view_cart":
            return {
                "items": [
                    {
                        "dish_id": "D1",
                        "name": "Paneer",
                        "quantity": 1,
                        "veg_type": "veg",
                        "allergens": [],
                    }
                ],
                "restaurant_id": "R1",
                "total_amount": 150,
            }
        assert name == "search_restaurants" and args["max_spice"] == 1
        dish = {
            "id": "D2",
            "restaurant_id": "R1",
            "name": "Dosa",
            "price": 130,
            "eta_minutes": 20,
            "allergens": [],
            "spice_level": 1,
        }
        return {"restaurants": [{"id": "R1", "matches": [dish]}]}

    monkeypatch.setattr(agent, "call", fake)
    state = {"spice": 4}
    await agent.turn(None, state, text, PROFILE)
    assert calls == ["view_cart", "search_restaurants"] and state["choices"]


@pytest.mark.skipif(os.getenv("TWIGGY_CHECKOUT_TEST") != "1", reason="Local demo only")
@pytest.mark.asyncio
async def test_hindi_end_to_end_pages():
    profile = dict(PROFILE, diet="veg", allergens=["peanut"])
    async with connection(BASE.removesuffix("/api"), fresh()) as client:
        state, seen = {}, set()
        for text in [
            "मुझे कुछ तीखा दिखाओ",
            "इसके अलावा और कुछ नहीं है क्या?",
            "मुझे तीखे में कुछ और विकल्प दिखाओ",
        ]:
            trace = []
            reply = await agent.turn(client, state, text, profile, trace.append)
            if seen:
                assert trace == ["view_cart"], reply
            assert state["choices"], reply
            for dish, _ in state["choices"]:
                assert dish["id"] not in seen and dish["spice_level"] >= 3
                seen.add(dish["id"])
        assert not (await call(client, "view_cart"))["items"]


@pytest.mark.parametrize(
    "phrase", ["something else", "show something else", "और कुछ दिखाओ"]
)
def test_another_page(phrase):
    assert agent.browse.followup_text(phrase, {}) == "more"
