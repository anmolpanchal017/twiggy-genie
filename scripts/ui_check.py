"""Exercise the actual Streamlit app against the local test API."""
from streamlit.testing.v1 import AppTest
from pathlib import Path
import time
app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"frontend/app.py"),default_timeout=30).run()
assert not app.exception
next(b for b in app.button if b.label=="Start a demo session").click().run()
assert not app.exception
assert app.chat_input
app.chat_input[0].set_value("fruit custard under 300").run()
assert not app.exception
assert any(b.label=="Yes, place order" for b in app.button)
assert app.session_state["agent"]["preview"]["total_amount"]<=300
next(b for b in app.button if b.label=="Yes, place order").click().run()
assert not app.exception
assert app.session_state["agent"]["order"]
print("PASS: Streamlit demo login, chat, preview, separate confirmation, and order")
