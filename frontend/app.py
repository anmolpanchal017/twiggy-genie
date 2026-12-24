
import streamlit as st
import httpx

st.set_page_config(
    page_title="Twiggy Genie",
    page_icon="🍔",
    layout="wide",
)

API_URL = "http://127.0.0.1:8000"

st.title("🍔 Twiggy Genie")
st.caption("Your AI-powered food ordering assistant")

with st.sidebar:
    st.header("System Status")

    try:
        response = httpx.get(
            f"{API_URL}/health",
            timeout=5.0,
        )
        response.raise_for_status()

        if response.json().get("status") == "healthy":
            st.success("Backend Connected")
        else:
            st.error("Backend Unhealthy")

    except httpx.HTTPError:
        st.error("Backend Disconnected")

    st.divider()
    st.header("🛒 Your Cart")
    st.info("Your cart is empty.")

st.subheader("Welcome to Genie!")
st.write("Your favourite food is just a conversation away.")
