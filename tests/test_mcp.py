from uuid import uuid4
import os
import httpx
import pytest
from genie.client import connection,call,ToolError
from test_checkout_live import fresh,BASE

pytestmark = pytest.mark.skipif(os.getenv("TWIGGY_CHECKOUT_TEST")!="1",reason="Isolated local DB only")
url=BASE.removesuffix('/api')

@pytest.mark.asyncio
async def test_mcp():
    assert httpx.post(url+'/mcp',trust_env=False).status_code==401
    async with connection(url,fresh()) as s:
        tools=(await s.list_tools()).tools
        assert len(tools)==8 and all(t.outputSchema and t.inputSchema for t in tools)
        restaurants=await call(s,"search_restaurants",max_price=150)
        assert restaurants['total']>0
        assert 'description' not in str(restaurants)
        menu=await call(s,'get_menu',restaurant_id="R031")
        assert any(i["id"]=="D0757" for i in menu["dishes"])
        await call(s,'add_to_cart',dish_id='D0757')
        assert (await call(s,'view_cart'))['total_amount']==124
        with pytest.raises(ToolError):await call(s,'place_order',confirmed=True)
        with pytest.raises(ToolError):await call(s,'add_to_cart',action='swap',replace_id='D0757',dish_id='D9999')
        p=await call(s,'preview_order')
        order=await call(s,'place_order',confirmation_id=p['confirmation_id'],confirmed=True)
        oid=order['order_id']
        assert (await call(s,'track_order',order_id=oid))['status']=='PLACED'
        assert (await call(s,'cancel_order',order_id=oid))['status']=='CANCELLED'
        assert (await call(s,'track_order',order_id=oid))['can_cancel'] is False
    async with connection(url,fresh()) as s:
        with pytest.raises(ToolError): await call(s,'track_order',order_id=oid)
