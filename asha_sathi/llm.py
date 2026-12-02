"""Thin wrapper over free-tier LLM providers. Two functions only:

    generate_json(system, user) -> str   (a JSON string)
    transcribe(audio_bytes, mime) -> str (Bengali text; Gemini only)

Keep provider SDK imports inside functions so tests run without keys/packages.
"""
from __future__ import annotations

from .config import settings


class LLMError(RuntimeError):
    pass


class RateLimitError(LLMError):
    """Provider returned HTTP 429 / RESOURCE_EXHAUSTED. Shown to user as a soft retry message."""


def _is_rate_limit(exc: Exception) -> bool:
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if code == 429:
        return True
    msg = str(exc).upper()
    return "RESOURCE_EXHAUSTED" in msg or "RATE LIMIT" in msg or "QUOTA" in msg


def generate_json(system: str, user: str) -> str:
    if settings.llm_provider == "gemini":
        return _gemini_json(system, user)
    if settings.llm_provider == "groq":
        return _groq_json(system, user)
    raise LLMError(f"Unknown LLM_PROVIDER={settings.llm_provider!r}")


def _gemini_json(system: str, user: str) -> str:
    from google import genai
    from google.genai import types

    if not settings.gemini_api_key:
        raise LLMError("GEMINI_API_KEY is not set")
    client = genai.Client(api_key=settings.gemini_api_key)
    try:
        resp = client.models.generate_content(
            model=settings.gemini_model,
            contents=user,
            config=types.GenerateContentConfig(
                system_instruction=system,
                response_mime_type="application/json",
                temperature=0.0,
            ),
        )
    except Exception as e:
        if _is_rate_limit(e):
            raise RateLimitError(str(e)) from e
        raise
    if not resp.text:
        raise LLMError("Empty response from Gemini")
    return resp.text


def _groq_json(system: str, user: str) -> str:
    from openai import OpenAI

    if not settings.groq_api_key:
        raise LLMError("GROQ_API_KEY is not set")
    client = OpenAI(api_key=settings.groq_api_key, base_url="https://api.groq.com/openai/v1")
    try:
        resp = client.chat.completions.create(
            model=settings.groq_model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            response_format={"type": "json_object"},
            temperature=0.0,
        )
    except Exception as e:
        if _is_rate_limit(e):
            raise RateLimitError(str(e)) from e
        raise
    return resp.choices[0].message.content or ""


def transcribe(audio: bytes, mime_type: str = "audio/ogg") -> str:
    """Gemini accepts Telegram voice notes (OGG/Opus) directly — no ffmpeg needed."""
    from google import genai
    from google.genai import types

    if not settings.gemini_api_key:
        raise LLMError("GEMINI_API_KEY is not set")
    client = genai.Client(api_key=settings.gemini_api_key)
    try:
        resp = client.models.generate_content(
            model=settings.gemini_model,
            contents=[
                types.Part.from_bytes(data=audio, mime_type=mime_type),
                "এই অডিওটি হুবহু বাংলা লিপিতে লিখুন। কিছু যোগ বা বাদ দেবেন না। "
                "শুধু লেখাটি দিন, অন্য কিছু নয়।",
            ],
            config=types.GenerateContentConfig(temperature=0.0),
        )
    except Exception as e:
        if _is_rate_limit(e):
            raise RateLimitError(str(e)) from e
        raise
    return (resp.text or "").strip()
