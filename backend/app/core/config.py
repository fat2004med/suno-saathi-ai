"""Application configuration.

Every setting can be supplied through environment variables or the `backend/.env`
file (copy `.env.example` to `.env`). Secrets never live in the Android app.
"""
from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    # ---- General -----------------------------------------------------------
    app_name: str = "Suno Saathi AI"
    environment: Literal["development", "production", "test"] = "development"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: str = "*"

    # ---- Security ----------------------------------------------------------
    # A random key is generated if none is configured (fine for local dev; tokens
    # become invalid when the server restarts). Set JWT_SECRET in production.
    jwt_secret: str = Field(default_factory=lambda: secrets.token_urlsafe(48))
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    refresh_token_days: int = 30
    media_link_seconds: int = 300
    rate_limit_per_minute: int = 120
    auth_rate_limit_per_minute: int = 10

    # ---- Storage -----------------------------------------------------------
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'data' / 'suno_saathi.db').as_posix()}"
    storage_dir: Path = BACKEND_DIR / "data" / "storage"
    max_upload_mb: int = 25
    max_audio_seconds: int = 600
    min_sample_seconds: float = 3.0
    storage_encryption_key: str = ""  # optional Fernet key (pip install cryptography)
    generated_audio_retention_days: int = 30

    # ---- Email (optional, for password reset). Without SMTP in development the
    # reset code is printed in the backend console and returned to the app.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""

    # ---- AI providers ------------------------------------------------------
    # LLM: "openai_compatible" (Groq, OpenRouter, Ollama, OpenAI, Gemini-compatible ...)
    #      or "rule_based" (offline/test mode, no key needed)
    llm_provider: Literal["openai_compatible", "rule_based"] = "rule_based"
    llm_base_url: str = "https://api.groq.com/openai/v1"
    llm_api_key: str = ""
    llm_model: str = "openai/gpt-oss-120b"
    llm_timeout_seconds: float = 45.0
    llm_max_tokens: int = 1024

    # STT: "openai_compatible" (Groq Whisper free tier), "faster_whisper" (local, optional)
    #      or "disabled"
    stt_provider: Literal["openai_compatible", "faster_whisper", "disabled"] = "disabled"
    stt_base_url: str = "https://api.groq.com/openai/v1"
    stt_api_key: str = ""
    stt_model: str = "whisper-large-v3-turbo"
    faster_whisper_model: str = "small"

    # Standard assistant TTS: "edge_tts" (free Microsoft neural voices incl. Urdu),
    # "test_tone" (offline test signal) or "disabled" (phone uses its own TTS)
    tts_provider: Literal["gemini", "edge_tts", "test_tone", "disabled"] = "edge_tts"
    # Google Gemini (free key at https://aistudio.google.com/apikey). Used for TTS
    # when TTS_PROVIDER=gemini; edge_tts is used automatically if Gemini fails.
    gemini_api_key: str = ""
    gemini_tts_model: str = "gemini-2.5-flash-preview-tts"
    gemini_voice_female: str = "Kore"
    gemini_voice_male: str = "Charon"
    tts_voice_female_ur: str = "ur-PK-UzmaNeural"
    tts_voice_male_ur: str = "ur-PK-AsadNeural"
    tts_voice_female_en: str = "en-US-JennyNeural"
    tts_voice_male_en: str = "en-US-GuyNeural"

    # Voice cloning: "http_endpoint" (self-hosted F5-TTS/XTTS server, see
    # scripts/voice_server), "gradio_space" (Hugging Face Space), "elevenlabs"
    # (paid), or "test" (offline test synthesiser, NOT a clone)
    clone_provider: Literal["http_endpoint", "gradio_space", "elevenlabs", "test"] = "test"
    clone_endpoint_url: str = ""
    clone_endpoint_token: str = ""
    clone_gradio_space: str = "mrfakename/E2-F5-TTS"
    clone_gradio_api_name: str = "/basic_tts"
    hf_token: str = ""
    elevenlabs_api_key: str = ""
    elevenlabs_model: str = "eleven_multilingual_v2"
    clone_timeout_seconds: float = 180.0

    @model_validator(mode="after")
    def _secure_defaults(self):
        if len(self.jwt_secret) < 32 or self.jwt_secret in ("change-me", "changeme"):
            if self.environment == "production":
                raise ValueError("JWT_SECRET must be a random string of at least 32 characters in production.")
            self.jwt_secret = secrets.token_urlsafe(48)  # dev: ephemeral key
        return self

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.storage_dir.mkdir(parents=True, exist_ok=True)
    if s.database_url.startswith("sqlite:///"):
        Path(s.database_url.replace("sqlite:///", "", 1)).parent.mkdir(parents=True, exist_ok=True)
    return s
