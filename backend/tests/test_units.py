"""Unit tests: language, intents, emotion, safety, audio analysis, providers."""
import asyncio
from datetime import datetime

import httpx
import pytest
from conftest import synth_speech_like, wav_bytes

from app.ai.emotion import detect_signals
from app.ai.intent import detect_intent, parse_reminder, safe_eval
from app.ai.language import detect_language
from app.ai.llm import ChatMessage, OpenAICompatibleLLM
from app.ai.safety import is_crisis
from app.core.config import get_settings
from app.core.errors import ProviderError
from app.voice.audio_analysis import analyze, prepare_reference

NOW = datetime(2026, 12, 11, 22, 0)  # Friday 10 PM


@pytest.mark.parametrize("text,lang", [
    ("آج کا موسم کیسا ہے؟", "ur"),
    ("Mujhe aaj ka schedule batao", "roman_ur"),
    ("Explain this topic in simple Urdu.", "en"),
    ("ਸਤ ਸ੍ਰੀ ਅਕਾਲ", "pa"),
])
def test_language(text, lang):
    assert detect_language(text) == lang


@pytest.mark.parametrize("text,due,amb", [
    ("Kal subah 8 baje mujhe reminder dena.", "2026-12-12T08:00", False),
    ("Kal mujhe 9 baje assignment submit karne ka reminder dena.", "2026-12-12T09:00", True),
    ("remind me tomorrow at 9 pm to call Ali", "2026-12-12T21:00", False),
    ("aaj shaam 5 baje yaad dilana", "2026-12-12T17:00", False),  # 5 PM today already passed -> tomorrow
    ("10 minute baad reminder dena chai", "2026-12-11T22:10", False),
    ("remind me in 2 hours to sleep", "2026-12-12T00:00", False),
    ("parson raat 10 baje reminder", "2026-12-13T22:00", False),
    ("remind me to buy 2 eggs tomorrow", "2026-12-12T09:00", True),
])
def test_reminder_parse(text, due, amb):
    r = parse_reminder(text, NOW)
    assert r["due_at"] == due and r["ambiguous"] == amb, r


def test_reminder_title_and_recurrence():
    r = parse_reminder("Kal mujhe 9 baje assignment submit karne ka reminder dena.", NOW)
    assert "assignment submit" in r["title"].lower()
    assert parse_reminder("har roz subah 7 baje dawai ka reminder", NOW)["recurrence"] == "daily"


def test_intents():
    assert detect_intent("Assalam o Alaikum, mujhe aaj ka schedule batao.", NOW).name == "list_reminders"
    assert detect_intent("what is 15% of 200?", NOW).name in ("calculate", "chat")
    assert detect_intent("2+2*3", NOW).data["result"] == 8
    assert detect_intent("apno se baat kholo", NOW).data["target"] == "apno_se_baat"
    assert detect_intent("Explain photosynthesis in simple Urdu", NOW).name == "chat"
    with pytest.raises(ValueError):
        safe_eval("__import__('os')")
    with pytest.raises(ValueError):
        safe_eval("9**9999")


def test_emotion_and_safety():
    assert detect_signals("Mama, aaj mera dil bohat udaas hai").label == "sadness"
    assert detect_signals("I passed my exam, so happy!").label == "happiness"
    assert detect_signals("Explain gravity").label == "neutral"
    assert detect_signals("main akela hoon").label == "loneliness"
    assert is_crisis("mujhe khudkushi ka khayal aata hai")
    assert is_crisis("میں خودکشی کے بارے میں سوچ رہا ہوں")
    assert not is_crisis("I want to kill this bug in my code")


def test_audio_analysis_and_reference():
    rep, x = analyze(wav_bytes(synth_speech_like(8.0)), min_seconds=3)
    assert 7.9 < rep.duration_s < 8.1 and rep.speech_ratio > 0.5 and rep.segments
    ref = prepare_reference(x, 16000, rep.segments, max_seconds=5)
    assert ref.size <= 5 * 16000 and abs(ref).max() <= 0.98
    loud = synth_speech_like(4.0) * 6
    rep2, _ = analyze(wav_bytes(loud.clip(-1, 1)), min_seconds=3)
    assert any("clipping" in i for i in rep2.issues)


class _MockClient(httpx.AsyncClient):
    handler = None

    def __init__(self, *a, **kw):
        kw["transport"] = httpx.MockTransport(_MockClient.handler)
        super().__init__(*a, **kw)


def test_openai_compatible_llm(monkeypatch):
    s = get_settings().model_copy(update={"llm_api_key": "k", "llm_base_url": "https://example.test/v1"})
    llm = OpenAICompatibleLLM(s)

    def ok(req):
        assert req.headers["authorization"] == "Bearer k"
        return httpx.Response(200, json={"choices": [{"message": {"content": "<think>x</think>Walaikum Assalam"}}]})

    _MockClient.handler = ok
    monkeypatch.setattr(httpx, "AsyncClient", _MockClient)
    r = asyncio.run(llm.generate([ChatMessage("user", "Salam")], language="roman_ur"))
    assert r.text == "Walaikum Assalam"
    _MockClient.handler = lambda req: httpx.Response(429, json={})
    with pytest.raises(ProviderError, match="quota"):
        asyncio.run(llm.generate([ChatMessage("user", "Salam")], language="en"))
    # not configured -> clear message, no request
    assert OpenAICompatibleLLM(get_settings().model_copy(update={"llm_api_key": ""})).is_configured()[0] is False


def test_storage_encryption(monkeypatch):
    fernet = pytest.importorskip("cryptography.fernet")
    Fernet = fernet.Fernet

    from app.services import storage

    s = get_settings()
    monkeypatch.setattr(s, "storage_encryption_key", Fernet.generate_key().decode())
    rel, enc = storage.save_bytes("enc-test", "samples", b"secret audio bytes", "wav")
    assert enc is True
    assert b"secret audio" not in (s.storage_dir / rel).read_bytes()
    assert storage.read_bytes(rel, True) == b"secret audio bytes"
    storage.delete(rel)


def test_gemini_tts_and_fallback(monkeypatch):
    import base64

    import numpy as np

    from app.voice.providers import GeminiTTSProvider, SynthResult

    s = get_settings().model_copy(update={"gemini_api_key": "g-key"})
    pcm = (np.sin(np.arange(2400) / 5) * 8000).astype("<i2").tobytes()

    def ok(req):
        assert req.headers["x-goog-api-key"] == "g-key"
        assert b"Pakistani Urdu" in req.content
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [
            {"inlineData": {"mimeType": "audio/L16;codec=pcm;rate=24000", "data": base64.b64encode(pcm).decode()}}]}}]})

    _MockClient.handler = ok
    monkeypatch.setattr(httpx, "AsyncClient", _MockClient)
    r = asyncio.run(GeminiTTSProvider(s).synthesize_speech("Assalam o Alaikum", language="roman_ur"))
    assert r.provider == "gemini" and r.audio[:4] == b"RIFF" and r.mime_type == "audio/wav"

    # quota exhausted -> edge-tts fallback is used
    _MockClient.handler = lambda req: httpx.Response(429, json={})
    called = {}

    async def fake_edge(self, text, **kw):
        called["edge"] = True
        return SynthResult(b"ID3", "audio/mpeg", "edge_tts", "x", False)

    from app.voice import providers
    monkeypatch.setattr(providers.EdgeTTSProvider, "synthesize_speech", fake_edge)
    r = asyncio.run(GeminiTTSProvider(s).synthesize_speech("Salam"))
    assert called["edge"] and r.provider == "edge_tts"
