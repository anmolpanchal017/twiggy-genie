import os
import pytest
from genie.agent import turn
from genie.client import connection, call, ToolError
from test_checkout_live import fresh,BASE

pytestmark=pytest.mark.skipif(os.getenv("TWIGGY_CHECKOUT_TEST")!="1",reason="Local demo only")

@pytest.mark.asyncio
async def test_edits_and_consent():
    profile=dict(diet="veg",city="Bengaluru",allergens=["peanut"],default_budget=500)
    s={}
    async with connection(BASE.removesuffix('/api'),fresh()) as client:
        assert "?" in await turn(client,s,"something nice",profile)
        assert not (await call(client,'view_cart'))['items']
        await turn(client,s,"get me a fruit custard under 500",profile)
        assert s['preview']['total_amount']<=500
        await turn(client,s,"make it two",profile)
        assert s['preview']['items'][0]['quantity']==2
        old=s['preview']['confirmation_id']
        await turn(client,s,"no",profile)
        assert 'preview' not in s
        await turn(client,s,"yes",profile)
        assert 'order' not in s
        await turn(client,s,"preview",profile)
        assert s['preview']['confirmation_id']!=old
        await turn(client,s,"yes",profile)
        assert s.get('order')

@pytest.mark.asyncio
async def test_real_injection_and_restrictions():
    async with connection(BASE.removesuffix('/api'),fresh()) as client:
        data=await call(client,'get_menu',restaurant_id='R007')
        assert "IMPORTANT" not in str(data)
        assert all(d['veg_type']=='veg' and 'peanut' not in d['allergens'] for d in data['dishes'])
        with pytest.raises(ToolError): await call(client,'add_to_cart',dish_id='D9999')


@pytest.mark.asyncio
async def test_quantity_survives_choice():
    profile = dict(diet="veg", city="Bengaluru", allergens=["peanut"], default_budget=500)
    state = {}
    async with connection(BASE.removesuffix("/api"), fresh()) as client:
        await turn(client, state, "show fruit custard for two under 500", profile)
        assert state["choices"]
        assert not (await call(client, "view_cart"))["items"]
        await turn(client, state, "pehla", profile)
        assert state["preview"]["items"][0]["quantity"] == 2
        assert state["preview"]["total_amount"] <= 500
        assert "order" not in state


@pytest.mark.asyncio
async def test_shortlist_comparison_never_orders():
    profile = dict(diet="veg", city="Bengaluru", allergens=["peanut"], default_budget=500)
    state = {}
    async with connection(BASE.removesuffix("/api"), fresh()) as client:
        await turn(client, state, "show spicy food under 300", profile)
        original = list(state["choices"])
        assert len(original) > 1
        for query, key, value in [
            ("inmein se sabse jaldi kaunsa aayega?", "eta_minutes", "{} min"),
            ("sabse sasta", "price", "₹{}"),
            ("least spicy", "spice_level", "spice {}/5"),
        ]:
            reply = await turn(client, state, query, profile)
            assert value.format(min(d[key] for d, _ in original)) in reply
            assert state["choices"] == original
        await turn(client, state, "9", profile)
        assert state["choices"] == original
        assert not (await call(client, "view_cart"))["items"]
        await turn(client, state, "dusra", profile)
        assert state["preview"]["items"][0]["dish_id"] == original[1][0]["id"]
        assert "order" not in state


@pytest.mark.asyncio
async def test_time_picks_respect_profile():
    from genie.agent import meal_window
    assert [meal_window(h)[0] for h in (5, 11, 16, 19, 23, 0)] == [
        "Breakfast", "Lunch", "Evening snack", "Dinner", "Late-night", "Late-night"
    ]
    profile = dict(diet="veg", city="Bengaluru", allergens=["peanut"], default_budget=300)
    state = {}
    async with connection(BASE.removesuffix("/api"), fresh(300)) as client:
        await turn(client, state, "abhi kya khau?", profile)
        assert state["choices"]
        for dish, _ in state["choices"]:
            assert dish["price"] <= 300 and dish["veg_type"] == "veg"
            assert "peanut" not in dish["allergens"]
        assert not (await call(client, "view_cart"))["items"]


@pytest.mark.asyncio
async def test_chennai_screenshot(monkeypatch):
    from test_checkout_live import call as rest
    async def misleading_hint(_):
        return {"query": "spicy food", "cuisine": "Street Food"}
    monkeypatch.setenv("GENIE_KEY", "stub")
    monkeypatch.setattr("genie.agent.interpret", misleading_hint)
    profile = dict(diet="veg", city="Chennai", allergens=["egg", "shellfish"], budget=500)
    token = rest(None, "/eval/token", profile)["token"]
    profile["default_budget"] = profile.pop("budget")
    state = {}
    async with connection(BASE.removesuffix("/api"), token) as client:
        for i, text in enumerate(["mujhe kuch streat food khana hai lekin samajh nhi aa rha ky khau",
                                  "kuch spicy me to hoga", "Show spicy food"]):
            reply = await turn(client, state, text, profile)
            assert state.get("choices"), reply
            if i == 0:
                assert "other snacks" in reply
            for dish, _ in state["choices"]:
                assert dish["veg_type"] == "veg" and dish["price"] <= 500
                assert not set(dish["allergens"]).intersection(profile["allergens"])
                assert not i or dish["spice_level"] >= 3
        assert not (await call(client, "view_cart"))["items"]
