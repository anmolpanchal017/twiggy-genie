import os
import pytest
from genie import agent, browse
from genie.client import connection, call
from test_checkout_live import BASE, fresh

profile = dict(city="Bengaluru", default_budget=500, diet="veg", allergens=["peanut"])
first = "iske alawa or kuch nhi hai kya"
second = "mujhe tikhe me kuch or option dikhao"


@pytest.mark.parametrize("text", [first, second, "iske alava aur koi options hai kya",
    "इसके अलावा और कुछ नहीं है क्या?", "मुझे तीखे में कुछ और विकल्प दिखाओ",
    "show more spicy options", "aur kuch dikha do"])
def test_followup(text):
    assert browse.followup_text(text, {"browse": {"args": {"min_spice": 3}}}) == "more"


@pytest.mark.parametrize("text", ["more under 200", "aur kuch without dairy",
    "not spicy", "less spicy", "show more paneer", "yes", "more spicy food under 300"])
def test_dont_swallow(text):
    assert browse.followup_text(text, {}) == text


@pytest.mark.skipif(os.getenv("TWIGGY_CHECKOUT_TEST") != "1", reason="Local demo only")
@pytest.mark.asyncio
async def test_three_pages_and_new_search(monkeypatch):
    async def wrong(_):
        pytest.fail("A paging request should not need the language model")
    monkeypatch.setenv("GENIE_KEY", "stub")
    monkeypatch.setattr(agent, "interpret", wrong)
    async with connection(BASE.removesuffix("/api"), fresh()) as client:
        state = {}
        seen = set()
        for text in ["Show spicy food", first, second]:
            trace = []
            reply = await agent.turn(client, state, text, profile, trace.append)
            assert state.get("choices"), reply
            if seen:
                assert trace == ["view_cart"]
            for d, _ in state["choices"]:
                assert d["id"] not in seen and d["spice_level"] >= 3
                seen.add(d["id"])
        for state in [{}, {"browse": {"args": {"query": "desserts"}}}]:
            await agent.turn(client, state, second, profile)
            assert state["choices"] and state["browse"]["args"]["min_spice"] == 3
        assert not (await call(client, "view_cart"))["items"]
