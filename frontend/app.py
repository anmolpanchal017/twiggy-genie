"""Genie web console. Credentials and chat state remain in the Streamlit session."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

import asyncio
import os
import time
import httpx
import streamlit as st
from dotenv import load_dotenv
from genie.client import connection,call
from genie.agent import turn

load_dotenv()
BASE=os.getenv("API_BASE_URL","http://127.0.0.1:8000").rstrip("/")
st.set_page_config(page_title="Twiggy Genie",page_icon="🍽️",layout="wide")
st.markdown("""<style>
.block-container{max-width:1100px;padding-top:2rem}
[data-testid="stSidebar"]{border-right:1px solid #e4e7df}
[data-testid="stChatMessage"]{border-radius:14px;padding:1rem}
</style>""",unsafe_allow_html=True)
S=st.session_state
for key,val in {"token":None,"history":[],"agent":{},"cart":None}.items():
    if key not in S:S[key]=val

def api(method,path,body=None):
    with httpx.Client(timeout=30,trust_env=False) as client:
        r=client.request(method,BASE+"/api"+path,json=body,
            headers={"Authorization":"Bearer "+S.token} if S.token else {})
        if r.is_error:
            detail=r.json().get("detail","Request failed")
            raise ValueError(detail if isinstance(detail,str) else "Please check the input fields.")
        return r.json()

def login(token):
    S.update(token=token,history=[],agent={},cart=None)
    st.rerun()

cities=["Bengaluru","Mumbai","Delhi","Hyderabad","Chennai","Pune"]
diets=["veg","jain","eggetarian","nonveg"]
allergens=["peanut","tree_nut","dairy","egg","gluten","soy","shellfish"]
centers={"Bengaluru":(12.9716,77.5946),"Mumbai":(19.076,72.8777),"Delhi":(28.6139,77.209),
"Hyderabad":(17.385,78.4867),"Chennai":(13.0827,80.2707),"Pune":(18.5204,73.8567)}

st.title("Twiggy Genie 🍽️")
st.caption("Made for your appetite. Tell Genie what you feel like eating.")
if not S.token:
    a,b=st.tabs(["Sign in / create account","Try the demo"])
    with a:
        mode=st.radio("Account",["Sign in","Sign up"],horizontal=True)
        with st.form("auth"):
            name=st.text_input("Name") if mode=="Sign up" else ""
            email=st.text_input("Email")
            password=st.text_input("Password",type="password")
            submit=st.form_submit_button(mode,type="primary")
        if submit:
            try:
                body=dict(email=email,password=password)
                if mode=="Sign up":body["full_name"]=name
                data=api("POST","/auth/"+("signup" if mode=="Sign up" else "login"),body)
                session=data.get("session") if mode=="Sign up" else data
                if session:login(session["access_token"])
                else:st.success("Confirm your email, then sign in.")
            except (ValueError,httpx.HTTPError) as e:st.error(str(e) if isinstance(e,ValueError) else "Backend unavailable.")
    with b:
        with st.form("demo"):
            city=st.selectbox("City",cities)
            diet=st.selectbox("Diet",diets)
            allergy=st.multiselect("Allergens to avoid",allergens)
            budget=st.number_input("Budget (₹)",min_value=1,max_value=100000,value=500)
            demo=st.form_submit_button("Start a demo session",type="primary")
        if demo:
            try:login(api("POST","/eval/token",dict(city=city,diet=diet,allergens=allergy,budget=budget))["token"])
            except (ValueError,httpx.HTTPError):st.error("Demo unavailable. Sign in to an account or enable evaluation mode locally.")
    st.stop()

try:profile=api("GET","/profile")
except (ValueError,httpx.HTTPError):
    st.error("Session unavailable or expired. Sign in again.")
    if st.button("Return to sign in"):S.token=None;st.rerun()
    st.stop()

def run_tool(name,**kw):
    async def run():
        async with connection(BASE,S.token) as session:return await call(session,name,**kw)
    return asyncio.run(run())

with st.sidebar:
    st.subheader("Your preferences")
    with st.expander("Delivery & dietary profile",expanded=not profile.get("city")):
        with st.form("profile"):
            city=st.selectbox("Delivery city",cities,index=cities.index(profile["city"]) if profile.get("city") in cities else 0)
            address=st.text_input("Address",value=profile["address"])
            diet=st.selectbox("Diet",diets,index=diets.index(profile["diet"]))
            allergy=st.multiselect("Allergens",sorted(set(allergens+profile["allergens"])),default=profile["allergens"])
            budget=st.number_input("Budget (₹)",min_value=1,max_value=100000,value=profile["default_budget"])
            use_center=st.checkbox("Use city centre for simulated ETA",value=True)
            lat=st.number_input("Latitude",value=float(profile["lat"] or centers[city][0]),format="%.6f")
            lng=st.number_input("Longitude",value=float(profile["lng"] or centers[city][1]),format="%.6f")
            save=st.form_submit_button("Save profile")
        if save:
            try:
                if not address.strip():raise ValueError("Enter a delivery address.")
                if use_center:lat,lng=centers[city]
                api("PATCH","/profile",dict(city=city,address=address,diet=diet,allergens=allergy,default_budget=budget,lat=lat,lng=lng))
                S.agent.pop("preview",None);S.agent.pop("challenge",None);st.rerun()
            except (ValueError,httpx.HTTPError) as e:st.error(str(e))
    st.caption(f"{profile.get('city') or 'Set delivery city'} · {profile['diet'].title()} · ₹{profile['default_budget']}")
    if st.button("Sign out",use_container_width=True):
        try:api("POST","/auth/logout")
        except Exception:pass
        S.update(token=None,history=[],agent={},cart=None);st.rerun()
    st.divider()
    st.subheader("Your cart")
    @st.fragment(run_every=5)
    def cart_panel():
        try:
            c=run_tool("view_cart")
            for i in c["items"]:st.write(f"{i['quantity']} × {i['name']} — ₹{i['subtotal']}")
            if not c["items"]:st.caption("Your cart is empty.")
            st.metric("Total",f"₹{c['total_amount']}")
            st.caption(f"Remaining budget ₹{c['remaining_budget']}")
            st.progress(min(1.,max(0.,c["total_amount"]/c["budget"])))
            if S.agent.get("order"):
                r=run_tool("track_order",order_id=S.agent["order"])
                st.divider();st.subheader("Order tracking")
                st.write(r["status"].replace("_"," ").title())
                for event in r["history"]:st.caption("✓ "+event["message"])
                st.caption("Accelerated delivery simulation")
        except Exception:st.warning("Cart or tracking temporarily unavailable.")
    cart_panel()

if not profile.get("city") or not profile.get("address") or profile.get("lat") is None:
    st.info("Save your delivery and dietary profile before ordering.")
    st.stop()

def render(msg):
    with st.chat_message(msg["role"]):
        st.text(msg["text"])
        if msg.get("tools"):
            with st.expander("Tool calls"):
                for name in msg["tools"]:st.code(name,language=None)
for msg in S.history:render(msg)

if not S.history:
    st.subheader("What sounds good today?")
    st.caption("Try “something spicy under ₹300 in 30 minutes” or “Jain lunch”.")
prompt=st.chat_input("Ask Genie for food, change your cart, or track an order")
# Separate button events act as literal user confirmation turns.
if S.agent.get("preview"):
    st.caption("Review your preview before confirming.")
    c1,c2=st.columns(2)
    if c1.button("Yes, place order" if not S.agent.get("challenge") else "Yes, confirm again",type="primary"):prompt="yes"
    if c2.button("No, keep cart"):prompt="no"
if prompt:
    user_msg=dict(role="user",text=prompt)
    S.history.append(user_msg);render(user_msg)
    trace=[]
    with st.chat_message("assistant"):
        status=st.status("Genie is checking your options…")
        def emit(name):
            trace.append(name);status.write(name)
        async def execute():
            async with connection(BASE,S.token) as session:
                return await turn(session,S.agent,prompt,profile,emit)
        try:
            reply=asyncio.run(execute())
            status.update(label="Finished",state="complete",expanded=False)
        except Exception:
            S.agent.pop("preview",None);S.agent.pop("challenge",None)
            reply="Connection interrupted. Check your cart or order history before retrying."
            status.update(label="Connection interrupted",state="error")
        def chunks():
            for word in reply.split(" "):
                yield word+" "
                time.sleep(.015)
        st.write_stream(chunks())
    S.history.append(dict(role="assistant",text=reply,tools=trace))
    st.rerun()

with st.sidebar:
    with st.expander("Recent orders"):
        try:
            orders=api("GET","/orders")
            for order in orders:
                if st.button(f"₹{order['total_amount']} · {order['order_id'][:8]}",key=order["order_id"]):
                    S.agent["order"]=order["order_id"];st.rerun()
        except Exception:st.caption("Order history unavailable.")
