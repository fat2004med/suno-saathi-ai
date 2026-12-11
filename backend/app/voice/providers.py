"""Voice provider abstraction.

Two families of providers share one interface:

* Standard TTS (assistant voices): edge_tts, test_tone
* Voice cloning (authorized voice profiles): http_endpoint, gradio_space,
  elevenlabs, test

`VoiceProvider` methods mirror the specification:
create_voice_profile, validate_voice_sample, generate_preview, synthesize_speech,
delete_voice_profile, get_processing_status.
"""
from __future__ import annotations

import asyncio
import io
import json
import math
import tempfile
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

import httpx
import numpy as np

from app.core.config import Settings, get_settings
from app.core.errors import ProviderError, ProviderNotConfigured
from app.voice.audio_analysis import TARGET_SR, AudioReport, analyze, to_wav_bytes


@dataclass
class SynthResult:
    audio: bytes
    mime_type: str
    provider: str
    voice_label: str
    is_clone: bool


@dataclass
class VoiceRef:
    """Everything a provider needs to speak in a profile's voice."""

    profile_id: str
    provider_voice_ref: str | None
    reference_wav: bytes | None
    reference_text: str
    language: str
    display_name: str


def _lang_code(lang: str) -> str:
    return {"roman_ur": "ur", "ur": "ur", "en": "en", "pa": "pa"}.get(lang, "ur")


def _speed_pct(speed: float) -> str:
    pct = int(round((speed - 1.0) * 100))
    return f"{pct:+d}%"


class VoiceProvider(ABC):
    name: str = "base"
    supports_cloning: bool = False

    def __init__(self, settings: Settings):
        self.s = settings

    def is_configured(self) -> tuple[bool, str]:
        return True, "ready"

    def validate_voice_sample(self, data: bytes) -> AudioReport:
        report, _ = analyze(data, max_seconds=self.s.max_audio_seconds, min_seconds=self.s.min_sample_seconds)
        return report

    async def create_voice_profile(self, ref: VoiceRef) -> str:
        """Register a speaker and return a provider-specific voice reference."""
        raise ProviderNotConfigured(self.name, "This provider does not support voice cloning.")

    @abstractmethod
    async def synthesize_speech(self, text: str, *, gender: str = "female", language: str = "ur", speed: float = 1.0,
                                pitch: int = 0, voice: VoiceRef | None = None) -> SynthResult: ...

    async def generate_preview(self, voice: VoiceRef, text: str | None = None, speed: float = 1.0) -> SynthResult:
        sample = text or (
            "Assalam o Alaikum. Yeh AI se banayi gayi awaaz ka preview hai."
            if _lang_code(voice.language) == "ur"
            else "Hello. This is a preview of an AI-generated voice."
        )
        return await self.synthesize_speech(sample, language=voice.language, voice=voice, speed=speed)

    async def delete_voice_profile(self, provider_voice_ref: str | None) -> None:
        return None

    def get_processing_status(self, provider_voice_ref: str | None) -> str:
        return "ready" if provider_voice_ref else "not_created"


# =========================================================== standard TTS providers
class TestToneProvider(VoiceProvider):
    """Offline, deterministic test signal. It is NOT speech; it exists so the full
    pipeline can be exercised without internet or credentials."""

    name = "test_tone"

    async def synthesize_speech(self, text, *, gender="female", language="ur", speed=1.0, pitch=0, voice=None):
        sr = TARGET_SR
        dur = min(max(len(text) * 0.055 / max(speed, 0.5), 0.8), 12.0)
        t = np.arange(int(sr * dur)) / sr
        f0 = (210 if gender == "female" else 120) * (2 ** (pitch / 12))
        syll = 0.5 * (1 - np.cos(2 * math.pi * 4.0 * t))  # ~4 syllables per second envelope
        tone = sum(np.sin(2 * math.pi * f0 * k * t) / k for k in range(1, 6))
        y = 0.25 * syll * tone / 2.3
        return SynthResult(to_wav_bytes(y.astype(np.float32), sr), "audio/wav", self.name, f"Test tone ({gender})", False)


class EdgeTTSProvider(VoiceProvider):
    """Free Microsoft Edge neural voices (internet required). Includes Urdu
    ur-PK-UzmaNeural (female) and ur-PK-AsadNeural (male). Unofficial service:
    no SLA, may be rate limited or change without notice."""

    name = "edge_tts"

    def _voice(self, gender: str, language: str) -> str:
        lang = _lang_code(language)
        if lang == "en":
            return self.s.tts_voice_male_en if gender == "male" else self.s.tts_voice_female_en
        return self.s.tts_voice_male_ur if gender == "male" else self.s.tts_voice_female_ur

    async def synthesize_speech(self, text, *, gender="female", language="ur", speed=1.0, pitch=0, voice=None):
        try:
            import edge_tts
        except ImportError as e:
            raise ProviderNotConfigured(self.name, "edge-tts is not installed.") from e
        v = self._voice(gender, language)
        comm = edge_tts.Communicate(text, v, rate=_speed_pct(speed), pitch=f"{int(pitch) * 5:+d}Hz")
        buf = io.BytesIO()
        try:
            async with asyncio.timeout(40):
                async for chunk in comm.stream():
                    if chunk["type"] == "audio":
                        buf.write(chunk["data"])
        except TimeoutError as e:
            raise ProviderError(self.name, "The voice service took too long to respond.") from e
        except Exception as e:  # noqa: BLE001
            raise ProviderError(self.name, f"Voice service unavailable ({type(e).__name__}). Check your internet connection.") from e
        if buf.tell() == 0:
            raise ProviderError(self.name, "The voice service returned no audio.")
        return SynthResult(buf.getvalue(), "audio/mpeg", self.name, v, False)


class GeminiTTSProvider(VoiceProvider):
    """Google Gemini text-to-speech: natural Urdu (incl. Roman Urdu) and English.
    Free tier with daily limits; falls back to edge-tts if Gemini is unavailable."""

    name = "gemini"
    url = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    def is_configured(self):
        if not self.s.gemini_api_key:
            return False, "GEMINI_API_KEY is not set (free key: https://aistudio.google.com/apikey)."
        return True, f"{self.s.gemini_tts_model} (fallback: edge-tts)"

    @staticmethod
    def _instruction(language: str, speed: float) -> str:
        pace = "slowly and clearly" if speed < 0.95 else "a little quickly" if speed > 1.1 else "at a natural pace"
        if language in ("ur", "roman_ur", "pa"):
            return f"Read the following aloud in natural, warm Pakistani Urdu, {pace}. Pronounce Roman Urdu words as Urdu, and English words naturally"
        return f"Read the following aloud in clear, warm, natural English, {pace}"

    async def _gemini(self, text, gender, language, speed) -> SynthResult:
        import base64
        import re as _re

        voice = self.s.gemini_voice_male if gender == "male" else self.s.gemini_voice_female
        body = {
            "contents": [{"parts": [{"text": f"{self._instruction(language, speed)}:\n{text}"}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
            },
        }
        try:
            async with httpx.AsyncClient(timeout=60) as c:
                r = await c.post(self.url.format(model=self.s.gemini_tts_model),
                                 headers={"x-goog-api-key": self.s.gemini_api_key}, json=body)
        except httpx.HTTPError as e:
            raise ProviderError(self.name, "Could not reach Gemini.") from e
        if r.status_code == 429:
            raise ProviderError(self.name, "Gemini voice free quota reached.")
        if r.status_code >= 400:
            raise ProviderError(self.name, f"Gemini voice error {r.status_code}: {r.text[:160]}")
        try:
            part = next(p for p in r.json()["candidates"][0]["content"]["parts"] if "inlineData" in p)
            pcm = base64.b64decode(part["inlineData"]["data"])
            m = _re.search(r"rate=(\d+)", part["inlineData"].get("mimeType", ""))
            rate = int(m.group(1)) if m else 24000
        except (KeyError, IndexError, StopIteration, ValueError) as e:
            raise ProviderError(self.name, "Gemini returned no audio.") from e
        x = np.frombuffer(pcm[: len(pcm) // 2 * 2], dtype="<i2").astype(np.float32) / 32768.0
        return SynthResult(to_wav_bytes(x, rate), "audio/wav", self.name, f"Gemini {voice}", False)

    async def synthesize_speech(self, text, *, gender="female", language="ur", speed=1.0, pitch=0, voice=None):
        if self.is_configured()[0]:
            try:
                return await self._gemini(text, gender, language, speed)
            except ProviderError:
                pass  # fall back to edge-tts below
        return await EdgeTTSProvider(self.s).synthesize_speech(text, gender=gender, language=language, speed=speed, pitch=pitch)


class DisabledTTSProvider(VoiceProvider):
    name = "disabled"

    def is_configured(self):
        return False, "Server speech output is disabled; the phone's built-in voice is used."

    async def synthesize_speech(self, text, **kw):
        raise ProviderNotConfigured(self.name, "Server speech output is disabled. The app will use the phone's built-in voice.")


# =========================================================== cloning providers
class TestCloneProvider(VoiceProvider):
    """Test mode for Voice Studio. Runs the whole pipeline (validation, consent,
    processing, preview, permissions) but speaks with the standard assistant voice.
    Output is clearly labelled 'Test voice - not a clone'."""

    name = "test"
    supports_cloning = True

    async def create_voice_profile(self, ref):
        if not ref.reference_wav:
            raise ProviderError(self.name, "No usable reference audio.", retryable=False)
        return f"test:{ref.profile_id}"

    async def synthesize_speech(self, text, *, gender="female", language="ur", speed=1.0, pitch=0, voice=None):
        base = get_standard_tts()
        if isinstance(base, DisabledTTSProvider):
            base = TestToneProvider(self.s)
        try:
            r = await base.synthesize_speech(text, gender=gender, language=language, speed=speed, pitch=pitch)
        except ProviderError:
            r = await TestToneProvider(self.s).synthesize_speech(text, gender=gender, speed=speed, pitch=pitch)
        r.voice_label = "Test voice - not a clone"
        r.provider = f"{self.name}+{r.provider}"
        r.is_clone = False
        return r

    def is_configured(self):
        return True, "Test mode: profiles are processed but speech uses a standard voice, not a clone."


class HttpEndpointCloneProvider(VoiceProvider):
    """Talks to a self-hosted cloning server (scripts/voice_server/server.py) that
    wraps F5-TTS (or another engine) on a GPU machine such as Google Colab/Kaggle.

    Contract:
      POST {url}/voices      multipart(audio, ref_text, language) -> {"voice_id": str}
      POST {url}/synthesize  json(voice_id, text, language, speed) -> audio/wav
      DELETE {url}/voices/{voice_id}
      GET  {url}/health
    """

    name = "http_endpoint"
    supports_cloning = True

    def _headers(self):
        return {"Authorization": f"Bearer {self.s.clone_endpoint_token}"} if self.s.clone_endpoint_token else {}

    def is_configured(self):
        if not self.s.clone_endpoint_url:
            return False, "CLONE_ENDPOINT_URL is not set."
        return True, f"Using {self.s.clone_endpoint_url}"

    def _url(self, path: str) -> str:
        ok, msg = self.is_configured()
        if not ok:
            raise ProviderNotConfigured(self.name, msg)
        return self.s.clone_endpoint_url.rstrip("/") + path

    async def create_voice_profile(self, ref):
        if not ref.reference_wav:
            raise ProviderError(self.name, "No usable reference audio.", retryable=False)
        try:
            async with httpx.AsyncClient(timeout=self.s.clone_timeout_seconds) as c:
                r = await c.post(
                    self._url("/voices"),
                    headers=self._headers(),
                    files={"audio": ("reference.wav", ref.reference_wav, "audio/wav")},
                    data={"ref_text": ref.reference_text, "language": _lang_code(ref.language), "name": ref.profile_id},
                )
        except httpx.HTTPError as e:
            raise ProviderError(self.name, "Could not reach the voice cloning server. Is it running?") from e
        if r.status_code >= 400:
            raise ProviderError(self.name, f"Voice server error {r.status_code}: {r.text[:200]}")
        return r.json()["voice_id"]

    async def synthesize_speech(self, text, *, gender="female", language="ur", speed=1.0, pitch=0, voice=None):
        if voice is None or not voice.provider_voice_ref:
            raise ProviderError(self.name, "This voice profile has not been processed yet.", retryable=False)
        payload = {"voice_id": voice.provider_voice_ref, "text": text, "language": _lang_code(language), "speed": speed}
        try:
            async with httpx.AsyncClient(timeout=self.s.clone_timeout_seconds) as c:
                r = await c.post(self._url("/synthesize"), headers=self._headers(), json=payload)
                if r.status_code == 404 and voice.reference_wav:  # server restarted: re-register
                    new_ref = await self.create_voice_profile(voice)
                    voice.provider_voice_ref = new_ref
                    payload["voice_id"] = new_ref
                    r = await c.post(self._url("/synthesize"), headers=self._headers(), json=payload)
        except httpx.HTTPError as e:
            raise ProviderError(self.name, "Could not reach the voice cloning server.") from e
        if r.status_code >= 400:
            raise ProviderError(self.name, f"Voice server error {r.status_code}.")
        return SynthResult(r.content, r.headers.get("content-type", "audio/wav").split(";")[0], self.name,
                           f"AI voice of {voice.display_name}", True)

    async def delete_voice_profile(self, provider_voice_ref):
        if not provider_voice_ref or not self.s.clone_endpoint_url:
            return
        try:
            async with httpx.AsyncClient(timeout=20) as c:
                await c.delete(self._url(f"/voices/{provider_voice_ref}"), headers=self._headers())
        except httpx.HTTPError:
            pass  # best effort; local data is deleted regardless


class GradioSpaceCloneProvider(VoiceProvider):
    """EXPERIMENTAL: calls a public Hugging Face Space running F5-TTS through
    gradio_client. Free, but shared, queued, rate limited, may sleep, and its API
    can change at any time. The public F5-TTS checkpoints are trained on English
    and Chinese, so Urdu output quality is limited."""

    name = "gradio_space"
    supports_cloning = True

    def is_configured(self):
        try:
            import gradio_client  # noqa: F401
        except ImportError:
            return False, "Install the optional package: pip install gradio_client"
        return True, f"Space {self.s.clone_gradio_space}"

    async def create_voice_profile(self, ref):
        ok, msg = self.is_configured()
        if not ok:
            raise ProviderNotConfigured(self.name, msg)
        # zero-shot model: the reference audio itself is the "voice"
        return f"zeroshot:{ref.profile_id}"

    async def synthesize_speech(self, text, *, gender="female", language="ur", speed=1.0, pitch=0, voice=None):
        ok, msg = self.is_configured()
        if not ok:
            raise ProviderNotConfigured(self.name, msg)
        if voice is None or not voice.reference_wav:
            raise ProviderError(self.name, "Reference audio missing.", retryable=False)
        from gradio_client import Client, handle_file

        def run() -> bytes:
            with tempfile.TemporaryDirectory() as td:
                ref_path = Path(td) / "ref.wav"
                ref_path.write_bytes(voice.reference_wav)
                client = Client(self.s.clone_gradio_space, hf_token=self.s.hf_token or None)
                result = client.predict(
                    ref_audio_input=handle_file(str(ref_path)),
                    ref_text_input=voice.reference_text or "",
                    gen_text_input=text,
                    remove_silence=False,
                    speed_slider=speed,
                    api_name=self.s.clone_gradio_api_name,
                )
                out = result[0] if isinstance(result, (list, tuple)) else result
                if isinstance(out, dict):
                    out = out.get("path") or out.get("value")
                return Path(out).read_bytes()

        try:
            audio = await asyncio.wait_for(asyncio.to_thread(run), timeout=self.s.clone_timeout_seconds)
        except Exception as e:  # noqa: BLE001
            raise ProviderError(self.name, f"The public voice Space failed or is busy ({type(e).__name__}). Try again later.") from e
        return SynthResult(audio, "audio/wav", self.name, f"AI voice of {voice.display_name}", True)


class ElevenLabsCloneProvider(VoiceProvider):
    """Paid option (Instant Voice Cloning requires a paid ElevenLabs plan).
    Supports Urdu through eleven_multilingual_v2."""

    name = "elevenlabs"
    supports_cloning = True
    base = "https://api.elevenlabs.io/v1"

    def is_configured(self):
        if not self.s.elevenlabs_api_key:
            return False, "ELEVENLABS_API_KEY is not set."
        return True, "ready"

    def _h(self):
        ok, msg = self.is_configured()
        if not ok:
            raise ProviderNotConfigured(self.name, msg)
        return {"xi-api-key": self.s.elevenlabs_api_key}

    async def create_voice_profile(self, ref):
        if not ref.reference_wav:
            raise ProviderError(self.name, "No usable reference audio.", retryable=False)
        try:
            async with httpx.AsyncClient(timeout=self.s.clone_timeout_seconds) as c:
                r = await c.post(
                    f"{self.base}/voices/add",
                    headers=self._h(),
                    data={"name": f"suno-saathi-{ref.profile_id[:12]}", "description": "Authorized private voice profile"},
                    files={"files": ("reference.wav", ref.reference_wav, "audio/wav")},
                )
        except httpx.HTTPError as e:
            raise ProviderError(self.name, "Could not reach ElevenLabs.") from e
        if r.status_code >= 400:
            raise ProviderError(self.name, f"ElevenLabs error {r.status_code}: {r.text[:200]}", retryable=False)
        return r.json()["voice_id"]

    async def synthesize_speech(self, text, *, gender="female", language="ur", speed=1.0, pitch=0, voice=None):
        if voice is None or not voice.provider_voice_ref:
            raise ProviderError(self.name, "This voice profile has not been processed yet.", retryable=False)
        body = {"text": text, "model_id": self.s.elevenlabs_model, "voice_settings": {"stability": 0.5, "similarity_boost": 0.8, "speed": speed}}
        try:
            async with httpx.AsyncClient(timeout=self.s.clone_timeout_seconds) as c:
                r = await c.post(f"{self.base}/text-to-speech/{voice.provider_voice_ref}", headers=self._h(), json=body)
        except httpx.HTTPError as e:
            raise ProviderError(self.name, "Could not reach ElevenLabs.") from e
        if r.status_code >= 400:
            raise ProviderError(self.name, f"ElevenLabs error {r.status_code}.")
        return SynthResult(r.content, "audio/mpeg", self.name, f"AI voice of {voice.display_name}", True)

    async def delete_voice_profile(self, provider_voice_ref):
        if not provider_voice_ref or not self.s.elevenlabs_api_key:
            return
        try:
            async with httpx.AsyncClient(timeout=20) as c:
                await c.delete(f"{self.base}/voices/{provider_voice_ref}", headers=self._h())
        except httpx.HTTPError:
            pass


# =========================================================== registry
_STANDARD = {"gemini": GeminiTTSProvider, "edge_tts": EdgeTTSProvider, "test_tone": TestToneProvider, "disabled": DisabledTTSProvider}
_CLONE = {
    "test": TestCloneProvider,
    "http_endpoint": HttpEndpointCloneProvider,
    "gradio_space": GradioSpaceCloneProvider,
    "elevenlabs": ElevenLabsCloneProvider,
}


def get_standard_tts(name: str | None = None) -> VoiceProvider:
    s = get_settings()
    return _STANDARD[name or s.tts_provider](s)


def get_clone_provider(name: str | None = None) -> VoiceProvider:
    s = get_settings()
    return _CLONE[name or s.clone_provider](s)


def provider_status() -> dict:
    tts = get_standard_tts()
    clone = get_clone_provider()
    return {
        "tts": {"name": tts.name, "configured": tts.is_configured()[0], "message": tts.is_configured()[1]},
        "clone": {"name": clone.name, "configured": clone.is_configured()[0], "message": clone.is_configured()[1],
                  "is_test_mode": clone.name == "test"},
    }


def dumps(obj) -> str:
    return json.dumps(obj, ensure_ascii=False)
