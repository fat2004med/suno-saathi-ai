"""Self-hosted voice-cloning server for Suno Saathi AI (CLONE_PROVIDER=http_endpoint).

Runs F5-TTS (zero-shot speaker conditioning from a short reference clip) on a
machine with an NVIDIA GPU — e.g. a free Google Colab or Kaggle GPU session.
It is NOT meant to run on the Intel UHD 620 laptop.

    pip install f5-tts fastapi uvicorn python-multipart
    export VOICE_SERVER_TOKEN=<long random string>
    python server.py               # listens on :7861

Expose it with a tunnel (e.g. `cloudflared tunnel --url http://localhost:7861`)
and put the public URL + token in backend/.env:
    CLONE_PROVIDER=http_endpoint
    CLONE_ENDPOINT_URL=https://<your-tunnel>.trycloudflare.com
    CLONE_ENDPOINT_TOKEN=<same token>

Honest limitations:
* The official F5-TTS checkpoints are trained on English and Chinese. Urdu text
  is synthesised poorly unless you load a community multilingual/Urdu
  fine-tune: set F5_CKPT_FILE and F5_VOCAB_FILE to it.
* Official F5-TTS model weights are CC-BY-NC (non-commercial). Check the
  licence of any checkpoint you use.
* Voices live in memory/disk of this server; the backend re-registers them
  automatically after a restart.
"""
from __future__ import annotations

import os
import tempfile
import uuid
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

TOKEN = os.environ.get("VOICE_SERVER_TOKEN", "")
VOICE_DIR = Path(os.environ.get("VOICE_DIR", tempfile.gettempdir())) / "suno_voices"
VOICE_DIR.mkdir(parents=True, exist_ok=True)
app = FastAPI(title="Suno Saathi voice server")
_model = None


def model():
    global _model
    if _model is None:
        from f5_tts.api import F5TTS

        kw = {}
        if os.environ.get("F5_CKPT_FILE"):
            kw["ckpt_file"] = os.environ["F5_CKPT_FILE"]
        if os.environ.get("F5_VOCAB_FILE"):
            kw["vocab_file"] = os.environ["F5_VOCAB_FILE"]
        _model = F5TTS(**kw)
    return _model


def auth(authorization: str = Header(default="")):
    if TOKEN and authorization != f"Bearer {TOKEN}":
        raise HTTPException(401, "invalid token")


@app.get("/health")
def health():
    return {"status": "ok", "model_loaded": _model is not None}


@app.post("/voices", dependencies=[Depends(auth)])
async def create_voice(audio: UploadFile = File(...), ref_text: str = Form(""), language: str = Form("ur"), name: str = Form("")):
    data = await audio.read()
    if not data or len(data) > 20 * 1024 * 1024:
        raise HTTPException(400, "invalid reference audio")
    vid = uuid.uuid4().hex
    d = VOICE_DIR / vid
    d.mkdir()
    (d / "ref.wav").write_bytes(data)
    (d / "ref.txt").write_text(ref_text, encoding="utf-8")
    return {"voice_id": vid}


class SynthIn(BaseModel):
    voice_id: str
    text: str
    language: str = "ur"
    speed: float = 1.0


@app.post("/synthesize", dependencies=[Depends(auth)])
def synthesize(body: SynthIn):
    d = VOICE_DIR / body.voice_id
    if not body.voice_id.isalnum() or not d.is_dir():
        raise HTTPException(404, "unknown voice")
    if not body.text.strip() or len(body.text) > 1500:
        raise HTTPException(400, "text must be 1-1500 characters")
    out = d / f"{uuid.uuid4().hex}.wav"
    try:
        # ref_text "" => F5-TTS transcribes the reference automatically
        model().infer(ref_file=str(d / "ref.wav"), ref_text=(d / "ref.txt").read_text(encoding="utf-8"),
                      gen_text=body.text, file_wave=str(out), speed=body.speed, remove_silence=True)
        return Response(out.read_bytes(), media_type="audio/wav")
    finally:
        out.unlink(missing_ok=True)


@app.delete("/voices/{voice_id}", dependencies=[Depends(auth)])
def delete_voice(voice_id: str):
    d = VOICE_DIR / voice_id
    if voice_id.isalnum() and d.is_dir():
        for f in d.iterdir():
            f.unlink()
        d.rmdir()
    return {"deleted": True}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "7861")))
