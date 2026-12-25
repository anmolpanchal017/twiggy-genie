import os
import pytest
from test_checkout_live import call, fresh, preview

pytestmark = pytest.mark.skipif(
    os.getenv("TWIGGY_CHECKOUT_TEST") != "1", reason="Local demo only"
)


def act(token, action, expected=200, **kw):
    return call(token, "/groups", dict(action=action, **kw), expected)


def test_shared_selections():
    host, guest = fresh(), fresh()
    pending = preview(host, 1)
    room = act(host, "create")["room"]
    data = act(guest, "view", room=room)
    assert not data["host"] and data["total"] is None and "address" not in str(data)
    act(guest, "import", 403, room=room, revision=0)
    act(guest, "close", 403, room=room)
    act(guest, "set", 422, room=room, revision=0, dish="D0001", qty=1)
    act(guest, "set", 422, room=room, revision=0, dish="D0757", qty=4)
    act(guest, "set", room=room, revision=0, dish="D0757", qty=1)
    act(host, "import", 409, room=room, revision=0)
    assert call(host, "/cart", method="GET")["total_amount"] == 124
    assert not call(guest, "/cart", method="GET")["items"]
    act(host, "import", room=room, revision=1)
    act(host, "import", 404, room=room, revision=1)
    assert call(host, "/cart", method="GET")["total_amount"] == 248
    call(host, "/orders/place", pending, 409)
    assert not call(host, "/orders", method="GET")


def test_changed_preferences_and_cart():
    host, guest = fresh(), fresh()
    preview(host, 1)
    room = act(host, "create")["room"]
    act(guest, "set", room=room, revision=0, dish="D0757", qty=1)
    call(guest, "/profile", dict(allergens=["milk"]), method="PATCH")
    act(host, "import", 422, room=room, revision=1)
    act(guest, "set", room=room, revision=1, dish="D0757", qty=0)
    act(guest, "set", 422, room=room, revision=2, dish="D0757", qty=1)
    call(host, "/cart/items/D0757", dict(quantity=2), method="PATCH")
    act(host, "import", 409, room=room, revision=2)


def test_favourite_isolation_and_profile_recheck():
    import httpx
    import json
    from uuid import uuid4
    from test_checkout_live import BASE

    def choices(t):
        r = httpx.post(
            BASE + "/web/chat",
            headers={"Authorization": f"Bearer {t}"},
            json={"text": "my favourites", "thread": str(uuid4())},
            timeout=20,
            trust_env=False,
        )
        r.raise_for_status()
        return json.loads(r.text.splitlines()[-1])["choices"]

    t, other = fresh(), fresh()
    for _ in range(2):
        call(t, "/orders/place", preview(t, 1), 201)
    result = choices(t)
    assert len(result) == 1 and result[0]["ordered_times"] == 2
    assert not choices(other)
    call(t, "/profile", dict(allergens=["milk"]), method="PATCH")
    assert not choices(t)
