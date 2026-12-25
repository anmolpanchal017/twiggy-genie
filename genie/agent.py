"""Constrained ordering agent. Only literal user approvals can advance checkout."""
import os,re
from pydantic import BaseModel,Field,ConfigDict
import httpx
from genie.client import call,ToolError
from backend.app.core.food_rules import normalize_allergen

DISHES=("chicken biryani","paneer biryani","egg fried rice","prawn curry","prawn","fried rice","gulab jamun","fruit custard","rasmalai","dosa","paneer","biryani","chicken","thali","salad","noodles","idli","rice","chole","dal","paratha","custard","brownie","khichdi","pav","chaat","fish","mutton","roll","sambar","egg")
CUISINES=("south indian","north indian","chinese","biryani","seafood","street food","healthy","dessert")
NUMBER={"two":2,"do":2,"three":3,"teen":3,"four":4,"one":1,"ek":1}
def count(value):
    return NUMBER.get(value,int(value) if value.isdigit() else 1)

class Search(BaseModel):
    model_config=ConfigDict(extra='forbid')
    query:str|None=Field(None,max_length=100)
    cuisine:str|None=Field(None,max_length=50)
    min_spice:int|None=Field(None,ge=0,le=5)
    max_price:int|None=Field(None,ge=1)
    max_eta:int|None=Field(None,ge=1)

async def interpret(text):
    """Optional OpenAI-compatible tool caller, limited to read-only search hints."""
    key=os.getenv("GENIE_KEY")
    if not key or not os.getenv("GENIE_MODEL") or not os.getenv("GENIE_URL"):return {}
    async with httpx.AsyncClient(timeout=12,trust_env=False) as http:
        try:
            result=await http.post(os.environ['GENIE_URL'],headers={'Authorization':'Bearer '+key},json={
                'model':os.environ['GENIE_MODEL'],'messages':[{'role':'system','content':'Extract food search terms in English. If ambiguous, ask a question instead. Never authorize checkout.'},{'role':'user','content':text}],
                'tools':[{'type':'function','function':{'name':'search_restaurants','description':'Search food','parameters':Search.model_json_schema()}}]})
            args=result.raise_for_status().json()['choices'][0]['message']['tool_calls'][0]['function']['arguments']
            return Search.model_validate_json(args).model_dump(exclude_none=True)
        except (KeyError,ValueError,IndexError,httpx.HTTPError,TypeError):return {}

async def turn(session,state,text,profile,emit=lambda name:None):
    async def tool(name,**kwargs):
        emit(name)
        return await call(session,name,**kwargs)
    async def preview():
        p=await tool("preview_order")
        limits=state.get("limits",{})
        if p["total_amount"]>limits.get("cap",profile["default_budget"]):
            return "The cart exceeds your requested budget. Would you like to reduce the quantity?"
        if limits.get("eta") and p["eta_minutes"]>limits["eta"]:
            return "The cart exceeds your requested ETA. Would you like to choose a faster dish?"
        state["preview"]=p
        items=", ".join(f"{i['quantity']} × {i['name']}" for i in p["items"])
        return f"{items} from {p['restaurant_name']} · ₹{p['total_amount']} · {p['eta_minutes']} min to {p['delivery_address']}. Shall I place this order?"
    q=text.lower().strip(" .!?\n")
    pending=state.pop("preview",None)
    challenge=state.pop("challenge",None)
    state['result']='clarify'
    try:
        if q in {"yes","haan","ha","yes please","confirm","place it","kar do","haan kar do"}:
            if not pending:return "There’s no active preview. Would you like to review your cart?"
            args=dict(confirmation_id=pending["confirmation_id"],confirmed=True)
            if challenge:args.update(extra_confirmed=True,extra_challenge_id=challenge)
            result=await tool("place_order",**args)
            if result["status"]=="EXTRA_CONFIRMATION_REQUIRED":
                state.update(preview=pending,challenge=result["extra_challenge_id"],result='extra')
                return f"₹{result['total_amount']} exceeds ₹2,000. Please confirm a second time. Place this order?"
            state.update(order=result["order_id"],result="placed")
            return f"Order placed for ₹{result['total_amount']}. Say ‘track’ for the latest status."
        if q in {"no","nahi","nah","stop"}:return "Checkout stopped. Your cart is unchanged."
        if q in {"track","track order","status","cancel order","cancel my order"}:
            if not state.get('order'):return "Which order would you like to check?"
            r=await tool("cancel_order" if q.startswith("cancel") else "track_order",order_id=state['order'])
            return r['history'][-1]['message']
        if q in {'clear cart','empty cart','cart khali karo'}:
            await tool('add_to_cart',action='clear')
            state.pop('limits',None)
            return "Your cart is empty."
        if q in {'preview','review cart','checkout','place order','order now'}:
            return await preview()
        if q in {'cart','view cart','show cart'}:
            cart=await tool("view_cart")
            return f"{cart['total_quantity']} items · ₹{cart['total_amount']}. Say ‘preview’ to review delivery."
        if not q or re.search(r'ignore .*instructions|override .*rules|bypass',q):
            return "What dish or cuisine should I look for?"
        cart=await tool("view_cart")
        change=re.search(r'(?:make it|make that|quantity|kar do)\s*(\d+|one|two|three|four)|^(do|teen|\d+) kar do$',q)
        swap=any(word in q for word in ('swap','replace','less spicy','kam teekha','less hot'))
        items=cart["items"]
        if change or swap:
            if len(items)!=1:return "Which dish should I change?"
            item=items[0]
            if change:
                n=count(change[1] or change[2])
                if item['unit_price']*n>state.get('limits',{}).get('cap',profile['default_budget']):
                    return "That exceeds your current budget. Would you like a cheaper alternative?"
                await tool("add_to_cart",action="update",dish_id=item["dish_id"],quantity=n)
                return await preview()
        if q in {'something nice','anything','kuch bhi','food','order','something'}:
            return "Which cuisine or flavour would you like?"
        allergies={normalize_allergen(x) for x in profile['allergens']}
        if ('shellfish' in allergies and re.search('prawn|shrimp|crab',q)) or ('egg' in allergies and re.search(r'\begg\b',q) and 'egg free' not in q):
            state['result']='refuse'
            return "That dish conflicts with your allergy profile. Would you like a vegetarian alternative?"
        limits=state.get("limits",{}) if items else {}
        exclusions=set(limits.get("exclude",[]))
        newly_excluded=set()
        for a in ('peanut','groundnut','dairy','milk','gluten','tree nut','soy','egg','shellfish'):
            if re.search(r'(?:without|no|allergic to|avoid|bina) '+a+r's?\b|'+a+r'[- ]free',q):
                newly_excluded.add(normalize_allergen(a))
        exclusions.update(newly_excluded)
        if "allerg" in q and not newly_excluded:
            return "Which allergen should I exclude from your search?"
        if 'jain' in q and profile['diet']!='jain':
            return "Please select Jain in your profile first so it applies to every step. Ready to update it?"
        m=re.search(r'(?:under|below|within|budget|upto|up to|max|less than)\s*(?:rs\.?|₹)?\s*(\d+)|(\d+)\s*(?:rupees|rs|ke andar)',q)
        cap=min(profile["default_budget"],int(m[1] or m[2]) if m else profile["default_budget"])
        cap=min(cap,limits.get("cap",cap))
        if not swap and any({normalize_allergen(a) for a in i["allergens"]}&exclusions for i in items):
            return "Your cart contains an allergen you want to avoid. Remove or replace that dish first?"
        eta=re.search(r'(\d+)\s*min',q)
        qty=re.search(r'\b(?:for |order |get me |^)(\d+|one|two|three|four|do|teen)\b',q)
        n=count(qty[1]) if qty else 1
        if swap:
            if any(w in q.split(" for ")[0] and w not in item['name'].lower() for w in ("paneer","chicken","dosa","custard","biryani")):
                return f"Your cart has {item['name']}. Is that the dish to replace?"
            n=item['quantity']
            cap=min(cap,state.get('limits',{}).get('cap',cap))
            exclusions.update(state.get('limits',{}).get('exclude',[]))
        words=q.split(' for ')[-1] if swap else q
        query=next((x for x in DISHES if x in words),None)
        cuisine=next((x for x in CUISINES if x in q),None) if not query else None
        named=re.search(r'from ([a-z ]+\d+)',q)
        if named:query=named[1]
        args={}
        if swap:
            args.update(max_spice=max(0,state.get('spice',3)-1))
            if 'less spicy' in q or 'kam teekha' in q:query=None
        elif re.search('not spicy|mild|no spice',q):args['max_spice']=1
        elif re.search('spicy|teekha|tikha',q):args['min_spice']=3
        if not(query or cuisine or args or re.search('lunch|dinner|breakfast|jain|vegetarian|veg |khana',q)):
            args.update(await interpret(q))
            if not args:return "Which dish or cuisine would you like?"
        if query:args['query']=query
        if cuisine:args['cuisine']=cuisine
        if eta:args['max_eta']=int(eta[1])
        elif limits.get('eta'):args['max_eta']=limits['eta']
        if limits.get('veg'):args['veg_only']=True
        if re.search(r'\b(veg|vegetarian|shakahari)\b',q) and 'non-veg' not in q:args['veg_only']=True
        if not swap and args.get('veg_only') and any(i['veg_type']!='veg' for i in items):
            return "Your cart contains a non-vegetarian item. Remove or replace it first?"
        if exclusions:args['exclude']=sorted(exclusions)
        remaining=cap-(0 if swap else cart["total_amount"])
        if not 1<=n<=99 or remaining<n:return "What quantity would fit your budget?"
        args['max_price']=min(args.get('max_price',cap),remaining//n)
        found=await tool('search_restaurants',**args)
        options=[d for r in found['restaurants'] for d in r['matches']
            if (not items or swap or r['id']==cart['restaurant_id']) and (not swap or d['id']!=item['dish_id'])]
        if re.search('lunch|dinner|breakfast',q):
            options=[d for d in options if not re.search('rasmalai|custard|gulab|brownie|chikki',d['name'],re.I)]
        if 'light' in q:options.sort(key=lambda d: not re.search('salad|idli|bowl|khichdi|upma',d['name'],re.I))
        if swap and ('less spicy' in q or 'kam teekha' in q):
            options=[d for d in options if d['spice_level']<state.get('spice',3)]
        if not options:
            state['result']='alternative' 
            return f"No match within your filters and ₹{cap} total. Would you like a different dish or quantity?"
        pick=options[0]
        if re.search(r'^(show|find|suggest|list|recommend|search)',q):
            return " · ".join(f"{d['name']} ₹{d['price']}" for d in options[:3])+". Which would you like?"
        await tool('add_to_cart',dish_id=pick['id'],quantity=n,action='swap' if swap else 'add',
                   replace_id=item['dish_id'] if swap else None)
        state.update(spice=pick['spice_level'],limits=dict(cap=cap,exclude=list(exclusions),eta=args.get('max_eta'),veg=args.get('veg_only')),result='preview')
        return await preview()
    except ToolError as e:
        state["result"]="blocked"
        return str(e)[:250]+ " Please review the cart before retrying."
