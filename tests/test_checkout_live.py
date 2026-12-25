"""Explicitly opt in. Creates evaluation users and simulated orders on local API."""
import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import httpx
import pytest

pytestmark = pytest.mark.skipif(os.getenv("TWIGGY_CHECKOUT_TEST") != "1",
                                reason="Requires isolated development database")
BASE = "http://127.0.0.1:8000/api"


def call(token, path, body=None, expected=200, method="POST"):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    r = httpx.request(method, BASE + path, json=body, headers=headers, timeout=45, trust_env=False)
    if r.status_code != expected:
        pytest.fail(f"{method} {path} expected {expected}, got {r.status_code}")
    return r.json()


def fresh(budget=500):
    return call(None, "/eval/token", dict(city="Bengaluru", diet="veg",
                allergens=["peanut"], budget=budget))["token"]


def preview(t, qty):
    call(t, "/cart/items", dict(dish_id="D0757", quantity=qty))
    result = call(t, "/orders/preview")
    assert result["total_amount"] == qty * 124
    return dict(confirmation_id=result["confirmation_id"], confirmed=True)


def test_rejection_replay_and_isolation():
    t, other = fresh(), fresh()
    body = preview(t, 3)
    place = "/orders/place"
    call(t, place, {"confirmed": True}, 422)
    call(t, place, dict(body, confirmed=False), 422)
    call(other, place, body, 404)
    call(t, place, dict(body, confirmation_id=str(uuid4())), 404)
    call(t, "/cart/items/D0757", {"quantity": 2}, method="PATCH")
    call(t, place, body, 409)
    body["confirmation_id"] = call(t, "/orders/preview")["confirmation_id"]
    call(t, "/profile", {"allergens": ["dairy"]}, method="PATCH")
    call(t, place, body, 422)
    call(t, "/profile", {"allergens": ["peanut"]}, method="PATCH")
    call(t, place, body, 409)
    body["confirmation_id"] = call(t, "/orders/preview")["confirmation_id"]
    result = call(t, place, body, 201)
    assert result["status"] == "PLACED" and result["total_amount"] == 248
    call(t, place, body, 409)
    assert call(t, "/cart", method="GET")["items"] == []


def test_second_approval():
    t = fresh(2500)
    body = preview(t, 17)
    path = "/orders/place"
    call(t, path, dict(body, extra_confirmed=True, extra_challenge_id=str(uuid4())), 422)
    challenge = call(t, path, body, 202)
    assert challenge["status"] == "EXTRA_CONFIRMATION_REQUIRED"
    assert call(t, "/cart", method="GET")["total_amount"] == 2108
    body.update(extra_challenge_id=challenge["extra_challenge_id"], extra_confirmed=True)
    assert call(t, path, body, 201)["total_amount"] == 2108


def test_concurrent_replay():
    t = fresh()
    body = preview(t, 1)

    def send(_):
        return httpx.post(BASE + "/orders/place", json=body, timeout=45, trust_env=False,
                          headers={"Authorization": f"Bearer {t}"}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(send, range(2))) == [201, 409]


def test_stream_is_owner_only():
    owner, other = fresh(), fresh()
    order = call(owner, "/orders/place", preview(owner, 1), 201)
    path = f"/web/orders/{order['order_id']}/events"
    call(other, path, method="GET", expected=404)
    with httpx.stream("GET", BASE + path, trust_env=False, timeout=10,
                      headers={"Authorization": f"Bearer {owner}"}) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        event = next(response.iter_lines())
        assert event.startswith("data: ") and order["order_id"] in event
