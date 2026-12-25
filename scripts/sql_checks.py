"""Real PostgreSQL integration tests for timing and SQL grants; no waiting for expiry."""
import os
os.environ.update(TWIGGY_LOCAL_DEMO="1",EVAL_ENABLED="true",
    SUPABASE_URL="http://localhost",SUPABASE_ANON_KEY="demo",SUPABASE_SERVICE_ROLE_KEY="demo")
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.db.demo import connect

def main():
    with TestClient(app) as client:
        def request(method,path,body=None,status=200,headers=None):
            r=client.request(method,path,json=body,headers=headers or {})
            assert r.status_code==status,(path,r.status_code,r.text[:200])
            return r.json()
        token=request("POST","/api/eval/token",dict(diet="veg",allergens=["peanut"],city="Bengaluru",budget=500))["token"]
        h={"Authorization":"Bearer "+token}
        def req(method,path,body=None,status=200):return request(method,path,body,status,h)
        req("POST","/api/cart/items",dict(dish_id="D0757",quantity=1))
        room=req("POST","/api/groups",dict(action="create"))["room"]
        with connect() as db:
            db.execute("UPDATE food_groups SET expires=now()-interval '1 minute' WHERE id=%s",(room,))
            for fn in ("food_group(uuid,text,uuid,text,integer,integer)","frequent_dishes(uuid)"):
                for role in ("anon","authenticated","service_role"):
                    permission=db.execute("SELECT has_function_privilege(%s,%s,'execute') AS ok",(role,fn)).fetchone()
                    assert permission["ok"] == (role=="service_role")
        req("POST","/api/groups",dict(action="view",room=room),404)
        p=req("POST","/api/orders/preview")
        with connect() as db:
            db.execute("UPDATE order_confirmations SET created_at=now()-interval '10 minutes',expires_at=now()-interval '5 minutes' WHERE id=%s",(p['confirmation_id'],))
            allowed=db.execute("SELECT has_function_privilege('authenticated','public.place_order(uuid,uuid,boolean,uuid,boolean)','execute') AS allowed").fetchone()
            assert not allowed['allowed']
        req("POST","/api/orders/place",dict(confirmation_id=p['confirmation_id'],confirmed=True),410)
        p=req("POST","/api/orders/preview")
        o=req("POST","/api/orders/place",dict(confirmation_id=p['confirmation_id'],confirmed=True),201)
        oid=o['order_id']
        with connect() as db:
            db.execute("UPDATE orders SET created_at=now()-interval '4 minutes' WHERE id=%s",(oid,))
            db.execute("UPDATE order_status_history SET created_at=(SELECT created_at FROM orders WHERE id=%s) WHERE order_id=%s",(oid,oid))
        r=req("GET",f"/api/orders/{oid}/track")
        assert [i['status'] for i in r['history']]==['PLACED','ACCEPTED','PREPARING','OUT_FOR_DELIVERY','DELIVERED'] or (
            r['status']=='DELIVERED' and set(i['status'] for i in r['history'])=={'PLACED','ACCEPTED','PREPARING','OUT_FOR_DELIVERY','DELIVERED'})
        req("POST",f"/api/orders/{oid}/cancel",dict(reason="late"),409)
        assert req("GET",f"/api/orders/{oid}/track")['status']=='DELIVERED'
        print("PASS expiry, role grants, lifecycle, late cancellation and tracking")
if __name__=="__main__":main()
