"""Test configuration: isolated temp database/storage, offline test providers.

All test audio is generated synthetically here — no real person's voice is used.
"""
from __future__ import annotations

import io
import math
import os
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
import pytest

_TMP = Path(tempfile.mkdtemp(prefix="suno-test-"))
os.environ.update(
    ENVIRONMENT="test",
    DATABASE_URL=f"sqlite:///{(_TMP / 'test.db').as_posix()}",
    STORAGE_DIR=str(_TMP / "storage"),
    LLM_PROVIDER="rule_based",
    STT_PROVIDER="disabled",
    TTS_PROVIDER="test_tone",
    CLONE_PROVIDER="test",
    JWT_SECRET="test-secret-key-that-is-long-enough-123456",
    MIN_SAMPLE_SECONDS="3",
)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


def synth_speech_like(seconds: float = 6.0, sr: int = 22050, f0: float = 160.0, noise: float = 0.003, seed: int = 0) -> np.ndarray:
    """Synthetic 'voice-like' signal: harmonic tone with syllable envelope and pauses."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(sr * seconds)) / sr
    vib = f0 * (1 + 0.03 * np.sin(2 * math.pi * 5 * t))
    phase = 2 * math.pi * np.cumsum(vib) / sr
    tone = sum(np.sin(k * phase) / k for k in range(1, 8))
    env = (0.5 * (1 - np.cos(2 * math.pi * 3.5 * t))) ** 2
    # pauses: 0.4 s silence every 1.6 s
    gate = ((t % 1.6) < 1.2).astype(float)
    y = 0.3 * env * gate * tone / 2.6 + noise * rng.standard_normal(t.size)
    return y.astype(np.float32)


def wav_bytes(y: np.ndarray, sr: int = 22050) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())
    return buf.getvalue()


def m4a_bytes(y: np.ndarray, sr: int = 22050) -> bytes:
    import av

    buf = io.BytesIO()
    with av.open(buf, "w", format="mp4") as out:
        st = out.add_stream("aac", rate=sr, layout="mono")
        pcm = (np.clip(y, -1, 1) * 32767).astype(np.int16)
        frame_size = 1024
        for i in range(0, pcm.size, frame_size):
            chunk = pcm[i : i + frame_size].reshape(1, -1)
            fr = av.AudioFrame.from_ndarray(chunk, format="s16", layout="mono")
            fr.sample_rate = sr
            for p in st.encode(fr):
                out.mux(p)
        for p in st.encode(None):
            out.mux(p)
    return buf.getvalue()


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


_counter = {"n": 0}


def make_user(client, name="Test User"):
    _counter["n"] += 1
    email = f"user{_counter['n']}_{os.getpid()}@example.com"
    r = client.post("/api/auth/register", json={"email": email, "password": "secret123", "display_name": name})
    assert r.status_code == 201, r.text
    tok = r.json()
    return {"email": email, "password": "secret123", "headers": {"Authorization": f"Bearer {tok['access_token']}"},
            "refresh": tok["refresh_token"], "id": tok["user"]["id"]}


@pytest.fixture
def user(client):
    return make_user(client)


@pytest.fixture
def other_user(client):
    return make_user(client, "Other")


@pytest.fixture(scope="session")
def good_wav():
    return wav_bytes(synth_speech_like(8.0))


@pytest.fixture(scope="session")
def good_m4a():
    return m4a_bytes(synth_speech_like(5.0, seed=1))


def approved_profile(client, user, good_wav, name="Mama", relationship="Mama"):
    h = user["headers"]
    p = client.post("/api/voice-profiles", json={"display_name": name, "relationship_label": relationship, "language": "roman_ur",
                                                  "speaking_style": "Speaks gently, uses simple Urdu"}, headers=h).json()
    pid = p["id"]
    r = client.post(f"/api/voice-profiles/{pid}/samples", files={"file": ("s.wav", good_wav, "audio/wav")},
                    data={"transcript": "test transcript"}, headers=h)
    assert r.status_code == 201, r.text
    r = client.post(f"/api/voice-profiles/{pid}/consent", json={
        "speaker_status": "deceased", "owns_or_permitted": True, "legal_family_authorization": True, "no_misuse_pledge": True,
        "consenting_person_name": "Ali", "authorizer_relationship": "Son"}, headers=h)
    assert r.status_code == 201, r.text
    job = client.post(f"/api/voice-profiles/{pid}/process", headers=h)
    assert job.status_code == 202, job.text
    j = client.get(f"/api/processing-jobs/{job.json()['id']}", headers=h).json()
    assert j["status"] == "succeeded", j
    r = client.patch(f"/api/voice-profiles/{pid}", json={"status": "approved"}, headers=h)
    assert r.status_code == 200 and r.json()["status"] == "approved", r.text
    return pid
