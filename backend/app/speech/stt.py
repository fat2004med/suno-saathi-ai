"""Speech-to-text provider adapters.

* openai_compatible: Groq Whisper (free tier with daily limits), OpenAI, or any
  server implementing /audio/transcriptions.
* faster_whisper: optional local CPU transcription (pip install faster-whisper).
  On an 8 GB laptop use "base" or "small"; it is slow for long audio.
* disabled: the phone's on-device recognizer is used instead.
"""
from __future__ import annotations

import asyncio
import io
from abc import ABC, abstractmethod
from dataclasses import dataclass

import httpx

from app.core.config import Settings, get_settings
from app.core.errors import ProviderError, ProviderNotConfigured


@dataclass
class Transcript:
    text: str
    language: str | None
    provider: str


def _whisper_lang(pref: str | None) -> str | None:
    return {"ur": "ur", "roman_ur": "ur", "en": "en"}.get(pref or "", None)


class STTProvider(ABC):
    name = "base"

    def __init__(self, s: Settings):
        self.s = s

    def is_configured(self) -> tuple[bool, str]:
        return True, "ready"

    @abstractmethod
    async def transcribe(self, audio: bytes, filename: str, language: str | None = None) -> Transcript: ...


class OpenAICompatibleSTT(STTProvider):
    name = "openai_compatible"

    def is_configured(self):
        key = self.s.stt_api_key or self.s.llm_api_key
        if not key:
            return False, "STT_API_KEY is not set (Groq offers free Whisper: console.groq.com)."
        return True, f"{self.s.stt_model} via {self.s.stt_base_url}"

    async def transcribe(self, audio, filename, language=None):
        ok, msg = self.is_configured()
        if not ok:
            raise ProviderNotConfigured(self.name, msg)
        key = self.s.stt_api_key or self.s.llm_api_key
        data = {"model": self.s.stt_model, "response_format": "verbose_json", "temperature": "0"}
        lang = _whisper_lang(language)
        if lang:
            data["language"] = lang
        try:
            async with httpx.AsyncClient(timeout=60) as c:
                r = await c.post(
                    self.s.stt_base_url.rstrip("/") + "/audio/transcriptions",
                    headers={"Authorization": f"Bearer {key}"},
                    data=data,
                    files={"file": (filename or "audio.m4a", audio)},
                )
        except httpx.HTTPError as e:
            raise ProviderError(self.name, "Could not reach the speech recognition service.") from e
        if r.status_code == 429:
            raise ProviderError(self.name, "Speech recognition free quota reached. Try again later or type your message.")
        if r.status_code >= 400:
            raise ProviderError(self.name, f"Speech recognition error ({r.status_code}).")
        j = r.json()
        return Transcript(text=(j.get("text") or "").strip(), language=j.get("language"), provider=self.name)


class FasterWhisperSTT(STTProvider):
    name = "faster_whisper"
    _model = None

    def is_configured(self):
        try:
            import faster_whisper  # noqa: F401
        except ImportError:
            return False, "Optional package not installed: pip install faster-whisper"
        return True, f"local model '{self.s.faster_whisper_model}' (CPU)"

    async def transcribe(self, audio, filename, language=None):
        ok, msg = self.is_configured()
        if not ok:
            raise ProviderNotConfigured(self.name, msg)
        from faster_whisper import WhisperModel

        def run():
            if FasterWhisperSTT._model is None:
                FasterWhisperSTT._model = WhisperModel(self.s.faster_whisper_model, device="cpu", compute_type="int8")
            segs, info = FasterWhisperSTT._model.transcribe(io.BytesIO(audio), language=_whisper_lang(language), vad_filter=True)
            return " ".join(s.text.strip() for s in segs), info.language

        try:
            text, lang = await asyncio.to_thread(run)
        except Exception as e:  # noqa: BLE001
            raise ProviderError(self.name, f"Local transcription failed ({type(e).__name__}).") from e
        return Transcript(text=text.strip(), language=lang, provider=self.name)


class DisabledSTT(STTProvider):
    name = "disabled"

    def is_configured(self):
        return False, "Server speech recognition is off; the phone's on-device recognizer is used."

    async def transcribe(self, audio, filename, language=None):
        raise ProviderNotConfigured(self.name, "Server speech recognition is not configured. Use the phone's voice input or type your message.")


def get_stt(name: str | None = None) -> STTProvider:
    s = get_settings()
    return {"openai_compatible": OpenAICompatibleSTT, "faster_whisper": FasterWhisperSTT, "disabled": DisabledSTT}[name or s.stt_provider](s)
