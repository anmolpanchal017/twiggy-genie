"""Opt-in Groq transcription. Never send third-party credentials to Groq."""

import os
import httpx


def voice_key():
    if os.getenv("GENIE_URL") == "https://api.groq.com/openai/v1/chat/completions":
        return os.getenv("GENIE_KEY")


def transcribe(audio: bytes) -> str:
    key = voice_key()
    if not key or not audio or len(audio) > 4_000_000:
        raise ValueError("Record a shorter request and check the Groq configuration.")
    with httpx.Client(timeout=30, trust_env=False) as client:
        r = client.post(
            "https://api.groq.com/openai/v1/audio/transcriptions",
            headers={"Authorization": f"Bearer {key}"},
            files={"file": ("request.wav", audio, "audio/wav")},
            data={
                "model": "whisper-large-v3-turbo",
                "prompt": "Hinglish, Indian dishes. Paneer, masala dosa, biryani, rupees.",
            },
        )
        text = r.raise_for_status().json().get("text", "").strip()
    if not text:
        raise ValueError("No speech detected.")
    return text
