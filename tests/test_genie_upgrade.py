import asyncio
import json

import httpx
import pytest
from genie import agent, voice


def test_actual_spicy_paneer_response(monkeypatch):
    monkeypatch.setenv("GENIE_KEY", "fake")
    monkeypatch.setenv("GENIE_URL", "https://example.invalid/chat")
    monkeypatch.setenv("GENIE_MODEL", "openai/gpt-oss-20b")

    async def post(self, url, **kw):
        assert [t["function"]["name"] for t in kw["json"]["tools"]] == [
            "search_restaurants"
        ]
        args = {"query": "spicy paneer", "max_price": 300, "max_eta": 30}
        function = {"name": "search_restaurants", "arguments": json.dumps(args)}
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"tool_calls": [{"function": function}]}}]},
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    assert asyncio.run(
        agent.interpret("Find spicy paneer under 300 rupees within 30 minutes")
    ) == dict(query="paneer", min_spice=3, max_price=300, max_eta=30)


@pytest.mark.parametrize(
    "text,cap",
    [
        ("Bhai 300 ke andar kuch teekha, moongfali nahi, 30 min", 300),
        ("spicy within 30 minutes, no peanuts", 500),
        ("300 rupaye tak chatpata bina peanuts in 30 minutes", 300),
    ],
)
def test_local_filters(monkeypatch, text, cap):
    monkeypatch.setenv("GENIE_KEY", "")
    calls = []

    async def call(session, name, **kw):
        calls.append(name)
        if name == "view_cart":
            return {"items": [], "total_amount": 0}
        assert name == "search_restaurants"
        assert kw == dict(min_spice=3, max_price=cap, max_eta=30, exclude=["peanut"])
        return {"restaurants": []}

    monkeypatch.setattr(agent, "call", call)
    asyncio.run(
        agent.turn(None, {}, text, dict(default_budget=500, diet="veg", allergens=[]))
    )
    assert calls == ["view_cart", "search_restaurants"]


def test_transcription_requires_groq(monkeypatch):
    monkeypatch.setenv("GENIE_KEY", "fake")
    monkeypatch.setenv("GENIE_URL", "https://example.invalid")
    with pytest.raises(ValueError):
        voice.transcribe(b"sample")
    monkeypatch.setenv("GENIE_URL", "https://api.groq.com/openai/v1/chat/completions")

    def post(self, url, **kw):
        assert url == "https://api.groq.com/openai/v1/audio/transcriptions"
        assert kw["files"]["file"][1] == b"sample"
        return httpx.Response(
            200, request=httpx.Request("POST", url), json={"text": "ek dosa"}
        )

    monkeypatch.setattr(httpx.Client, "post", post)
    assert voice.transcribe(b"sample") == "ek dosa"
