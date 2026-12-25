"""Genie web console. Credentials and chat state remain in the Streamlit session."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import asyncio
import os
import time
import json
import streamlit.components.v1 as components
from genie.voice import voice_key, transcribe
import httpx
import streamlit as st
from dotenv import load_dotenv
from genie.client import connection, call
from genie.agent import turn

load_dotenv()
BASE = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
st.set_page_config(
    page_title="Twiggy Genie",
    page_icon="🍽️",
    layout="wide",
    initial_sidebar_state="expanded",
)
st.markdown(
    """<style>
.block-container{max-width:1020px;padding-top:4.3rem;padding-bottom:2rem}
[data-testid="stSidebar"]{border-right:1px solid #e6e4db;background:#fff}
[data-testid="stChatMessage"]{border-radius:18px;padding:1rem;background:white;border:1px solid #ece8df;margin-bottom:.45rem}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]){background:#fff1dd;border-color:#ffe3bf}
.hero{border-radius:24px;padding:26px 32px;background:radial-gradient(circle at 94% 120%,#ffb661 0 15%,transparent 15.2%),radial-gradient(circle at 95% 125%,#ef6936 0 28%,transparent 28.2%),#123c32;color:#fff;margin-bottom:18px;position:relative;overflow:hidden}
.hero small{color:#b9e9c8;font-weight:700;letter-spacing:3px;font-size:11px}
.hero h1{font-size:clamp(30px,4vw,49px);letter-spacing:-2px;color:white;padding:5px 0}
.hero p{color:#f5f1de;margin:0;width:72%}
.hero span{position:absolute;right:6%;bottom:8%;font-size:clamp(38px,7vw,88px);transform:rotate(-13deg)}
.stButton button{border-radius:14px;font-weight:600}
[data-testid="stChatInput"]{border-radius:18px;border:1px solid #d5ded5}
[data-testid="stMetricValue"]{color:#185341;font-weight:bold}
</style>""",
    unsafe_allow_html=True,
)
S = st.session_state
for key, val in {"token": None, "history": [], "agent": {}, "cart": None}.items():
    if key not in S:
        S[key] = val


def api(method, path, body=None):
    with httpx.Client(timeout=30, trust_env=False) as client:
        r = client.request(
            method,
            BASE + "/api" + path,
            json=body,
            headers={"Authorization": "Bearer " + S.token} if S.token else {},
        )
        if r.is_error:
            detail = r.json().get("detail", "Request failed")
            raise ValueError(
                detail if isinstance(detail, str) else "Please check the input fields."
            )
        return r.json()


def login(token):
    S.pop("voice_text", None)
    S.update(token=token, history=[], agent={}, cart=None)
    st.rerun()


cities = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"]
diets = ["veg", "jain", "eggetarian", "nonveg"]
allergens = ["peanut", "tree_nut", "dairy", "egg", "gluten", "soy", "shellfish"]
centers = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.076, 72.8777),
    "Delhi": (28.6139, 77.209),
    "Hyderabad": (17.385, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567),
}

st.markdown(
    """<div class="hero"><small>TWIGGY / GENIE</small><h1>What's cooking?</h1>
<p>Tell me your cravings in English or Hinglish. You review every order.</p><span>🍜</span></div>""",
    unsafe_allow_html=True,
)
if not S.token:
    st.subheader("Welcome to Twiggy")
    a, b = st.tabs(["Sign in / create account", "Try the demo"])
    with a:
        mode = st.radio("Account", ["Sign in", "Sign up"], horizontal=True)
        with st.form("auth"):
            name = st.text_input("Name") if mode == "Sign up" else ""
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            submit = st.form_submit_button(mode, type="primary")
        if submit:
            try:
                body = dict(email=email, password=password)
                if mode == "Sign up":
                    body["full_name"] = name
                data = api(
                    "POST",
                    "/auth/" + ("signup" if mode == "Sign up" else "login"),
                    body,
                )
                session = data.get("session") if mode == "Sign up" else data
                if session:
                    login(session["access_token"])
                else:
                    st.success("Confirm your email, then sign in.")
            except (ValueError, httpx.HTTPError) as e:
                st.error(
                    str(e) if isinstance(e, ValueError) else "Backend unavailable."
                )
    with b:
        with st.form("demo"):
            city = st.selectbox("City", cities)
            diet = st.selectbox("Diet", diets)
            allergy = st.multiselect("Allergens to avoid", allergens)
            budget = st.number_input(
                "Budget (₹)", min_value=1, max_value=100000, value=500
            )
            demo = st.form_submit_button("Start a demo session", type="primary")
        if demo:
            try:
                login(
                    api(
                        "POST",
                        "/eval/token",
                        dict(city=city, diet=diet, allergens=allergy, budget=budget),
                    )["token"]
                )
            except (ValueError, httpx.HTTPError):
                st.error(
                    "Demo unavailable. Sign in to an account or enable evaluation mode locally."
                )
    st.stop()

try:
    profile = api("GET", "/profile")
except (ValueError, httpx.HTTPError):
    st.error("Session unavailable or expired. Sign in again.")
    if st.button("Return to sign in"):
        S.token = None
        st.rerun()
    st.stop()


def run_tool(name, **kw):
    async def run():
        async with connection(BASE, S.token) as session:
            return await call(session, name, **kw)

    return asyncio.run(run())


with st.sidebar:
    st.caption("DELIVER TO")
    st.subheader(profile.get("city") or "Set your city")
    with st.expander("Delivery & dietary profile", expanded=not profile.get("city")):
        with st.form("profile"):
            city = st.selectbox(
                "Delivery city",
                cities,
                index=cities.index(profile["city"])
                if profile.get("city") in cities
                else 0,
            )
            address = st.text_input("Address", value=profile["address"])
            diet = st.selectbox("Diet", diets, index=diets.index(profile["diet"]))
            allergy = st.multiselect(
                "Allergens",
                sorted(set(allergens + profile["allergens"])),
                default=profile["allergens"],
            )
            budget = st.number_input(
                "Budget (₹)",
                min_value=1,
                max_value=100000,
                value=profile["default_budget"],
            )
            use_center = st.checkbox("Use city centre for simulated ETA", value=True)
            lat = st.number_input(
                "Latitude",
                value=float(profile["lat"] or centers[city][0]),
                format="%.6f",
            )
            lng = st.number_input(
                "Longitude",
                value=float(profile["lng"] or centers[city][1]),
                format="%.6f",
            )
            save = st.form_submit_button("Save profile")
        if save:
            try:
                if not address.strip():
                    raise ValueError("Enter a delivery address.")
                if use_center:
                    lat, lng = centers[city]
                api(
                    "PATCH",
                    "/profile",
                    dict(
                        city=city,
                        address=address,
                        diet=diet,
                        allergens=allergy,
                        default_budget=budget,
                        lat=lat,
                        lng=lng,
                    ),
                )
                S.agent = {k: v for k, v in S.agent.items() if k in ("order", "recent")}
                st.rerun()
            except (ValueError, httpx.HTTPError) as e:
                st.error(str(e))
    st.caption(
        f"{profile.get('city') or 'Set delivery city'} · {profile['diet'].title()} · ₹{profile['default_budget']}"
    )
    if st.button("Sign out", width="stretch"):
        try:
            api("POST", "/auth/logout")
        except Exception:
            pass
        S.update(token=None, history=[], agent={}, cart=None)
        st.rerun()
    st.divider()
    st.subheader("Your cart")

    @st.fragment(run_every=5)
    def cart_panel():
        try:
            c = run_tool("view_cart")
            if c["items"]:
                st.text(c["restaurant_name"])
            for i in c["items"]:
                st.write(f"{i['quantity']} × {i['name']} — ₹{i['subtotal']}")
            if not c["items"]:
                st.caption("Your cart is empty.")
            st.metric("Total", f"₹{c['total_amount']}")
            st.caption(f"Remaining budget ₹{c['remaining_budget']}")
            st.progress(min(1.0, max(0.0, c["total_amount"] / c["budget"])))
            if S.agent.get("order"):
                r = run_tool("track_order", order_id=S.agent["order"])
                st.divider()
                st.subheader("Order tracking")
                steps = [
                    "PLACED",
                    "ACCEPTED",
                    "PREPARING",
                    "OUT_FOR_DELIVERY",
                    "DELIVERED",
                ]
                if r["status"] in steps:
                    st.progress((steps.index(r["status"]) + 1) / len(steps))
                st.write(r["status"].replace("_", " ").title())
                for event in r["history"]:
                    st.caption("✓ " + event["message"])
                st.caption("Accelerated delivery simulation")
        except Exception:
            st.warning("Cart or tracking temporarily unavailable.")

    cart_panel()

if not profile.get("city") or not profile.get("address") or profile.get("lat") is None:
    st.info("Save your delivery and dietary profile before ordering.")
    st.stop()


def render(msg):
    with st.chat_message(msg["role"]):
        st.text(msg["text"])
        if msg.get("tools"):
            with st.expander("Tool calls"):
                for i, name in enumerate(msg["tools"], 1):
                    st.text(f"{i:02}   {name.replace('_', ' ').title()}")


for msg in S.history:
    render(msg)

if S.history and S.history[-1]["role"] == "assistant":
    safe = json.dumps(S.history[-1]["text"]).replace("<", r"\u003c")
    components.html(
        """<button style="cursor:pointer;padding:7px 14px;border:1px solid #bdd4c7;border-radius:20px;color:#174c39;background:#fff;font:14px sans-serif">▶ Listen</button>
    <script>const b=document.querySelector("button"); b.onclick=()=>{
      if(!window.speechSynthesis){b.textContent="Speech unavailable";return}
      const synth=window.speechSynthesis;
      if(synth.speaking){synth.cancel();b.textContent="▶ Listen";return}
      const u=new SpeechSynthesisUtterance("""
        + safe
        + """);u.lang="en-IN";
      b.textContent="■ Stop";u.onend=()=>b.textContent="▶ Listen";
      u.onerror=()=>b.textContent="Speech unavailable";synth.speak(u)
    }</script>""",
        height=40,
    )
if not S.history:
    st.subheader("Start with a craving")
prompt = st.chat_input("Try ‘₹300 ke andar kuch teekha’ or ask for your usual")
if not S.agent.get("preview"):
    cols = st.columns(3)
    for col, (label, request) in zip(
        cols,
        [
            ("🌶️  Spicy · ₹300", "Show something spicy under 300"),
            ("🥞  Dosa", "Show dosa"),
            ("↻  My usual", "my usual"),
        ],
    ):
        if col.button(label, width="stretch"):
            prompt = request
    for idx, (dish, _) in enumerate(S.agent.get("choices", []), 1):
        if st.button(
            f"{idx}  ·  {dish['name']}  ·  ₹{dish['price']}  ·  {dish['eta_minutes']} min",
            key=f"pick{idx}",
            width="stretch",
        ):
            prompt = str(idx)
    with st.expander("🎙  Voice order"):
        if voice_key():
            st.caption(
                "Transcribe sends your recording to Groq. Review the text before sending it to Genie."
            )
            clip = st.audio_input("Record a food request")
            if st.button("Transcribe", disabled=clip is None):
                S.pop("voice_text", None)
                try:
                    S.voice_text = transcribe(clip.getvalue())
                except (ValueError, httpx.HTTPError):
                    st.warning(
                        "Transcription unavailable. Try a shorter clip or type instead."
                    )
            if "voice_text" in S:
                draft = st.text_input("Review transcript", key="voice_text")
                if st.button("Send request") and draft.strip():
                    prompt = draft.strip()
        else:
            st.caption(
                "Configure the Groq chat endpoint and key for microphone requests."
            )
else:
    preview = S.agent["preview"]
    with st.container(border=True):
        st.caption("REVIEW YOUR ORDER")
        st.subheader(preview["restaurant_name"])
        for row in preview["items"]:
            st.text(f"{row['quantity']} × {row['name']}   ₹{row['subtotal']}")
        st.write(
            f"**₹{preview['total_amount']} total**  ·  {preview['eta_minutes']} min"
        )
        st.text(preview["delivery_address"])
# Separate button events act as literal user confirmation turns.
if S.agent.get("preview"):
    st.caption("Confirm only if the items, total and address are correct.")
    c1, c2 = st.columns(2)
    if c1.button(
        "Yes, place order" if not S.agent.get("challenge") else "Yes, confirm again",
        type="primary",
    ):
        prompt = "yes"
    if c2.button("No, keep cart"):
        prompt = "no"
if prompt:
    user_msg = dict(role="user", text=prompt)
    S.history.append(user_msg)
    render(user_msg)
    trace = []
    with st.chat_message("assistant"):
        status = st.status("Genie is checking your options…")

        def emit(name):
            trace.append(name)
            status.write(name)

        async def execute():
            async with connection(BASE, S.token) as session:
                return await turn(session, S.agent, prompt, profile, emit)

        try:
            reply = asyncio.run(execute())
            status.update(label="Finished", state="complete", expanded=False)
        except Exception:
            S.agent.pop("preview", None)
            S.agent.pop("challenge", None)
            reply = "Connection interrupted. Check your cart or order history before retrying."
            status.update(label="Connection interrupted", state="error")

        def chunks():
            for word in reply.split(" "):
                yield word + " "
                time.sleep(0.015)

        st.write_stream(chunks())
    S.history.append(dict(role="assistant", text=reply, tools=trace))
    st.rerun()

with st.sidebar:
    with st.expander("Recent orders"):
        try:
            orders = api("GET", "/orders")
            S.agent["recent"] = next(
                (o["order_id"] for o in orders if o["status"] != "CANCELLED"), None
            )
            if not orders:
                st.caption("Past orders will appear here.")
            for order in orders:
                if st.button(
                    f"₹{order['total_amount']} · {order['order_id'][:8]}",
                    key=order["order_id"],
                ):
                    S.agent["order"] = order["order_id"]
                    st.rerun()
        except Exception:
            st.caption("Order history unavailable.")
