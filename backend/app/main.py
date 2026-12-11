"""Suno Saathi AI backend — FastAPI application entry point.

Run (development):  uvicorn app.main:app --host 0.0.0.0 --port 8000
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from logging.handlers import RotatingFileHandler

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.ai.llm import get_llm
from app.api import auth, conversations, media, memories, privacy, reminders, speech, voice_profiles, ws
from app.core.config import BACKEND_DIR, get_settings
from app.core.database import SessionLocal, engine, init_db
from app.security.rate_limit import RateLimitMiddleware
from app.speech.stt import get_stt
from app.voice.providers import provider_status

VERSION = "1.0.0"


def _setup_logging() -> None:
    log_dir = BACKEND_DIR / "data" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(log_dir / "backend.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8")  # bounded logs
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger("suno")
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    root.addHandler(logging.StreamHandler())


@asynccontextmanager
async def lifespan(app: FastAPI):
    _setup_logging()
    init_db()
    from app.services.speech import cleanup_generated

    db = SessionLocal()
    try:
        removed = cleanup_generated(db)
        if removed:
            logging.getLogger("suno").info("Removed %d expired generated audio files", removed)
    finally:
        db.close()
    yield


app = FastAPI(title="Suno Saathi AI API", version=VERSION, lifespan=lifespan)

s = get_settings()
app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in s.cors_origins.split(",")] if s.cors_origins else [],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(StarletteHTTPException)
async def http_exc(_: Request, exc: StarletteHTTPException):
    detail = exc.detail if isinstance(exc.detail, dict) else {"code": "error", "message": str(exc.detail), "retryable": False}
    return JSONResponse(status_code=exc.status_code, content={"detail": detail}, headers=getattr(exc, "headers", None))


@app.exception_handler(RequestValidationError)
async def validation_exc(_: Request, exc: RequestValidationError):
    first = exc.errors()[0] if exc.errors() else {}
    field = ".".join(str(x) for x in first.get("loc", [])[1:])
    msg = str(first.get("msg", "Invalid input")).replace("Value error, ", "")
    return JSONResponse(status_code=422, content={"detail": {"code": "validation_error", "message": f"{field}: {msg}" if field else msg,
                                                              "retryable": False, "errors": exc.errors().__repr__()[:1000]}})


@app.exception_handler(OperationalError)
async def db_exc(_: Request, exc: OperationalError):
    logging.getLogger("suno").exception("database error")
    return JSONResponse(status_code=503, content={"detail": {"code": "database_unavailable", "message": "The database is not available. Please try again.", "retryable": True}})


@app.exception_handler(Exception)
async def unhandled(_: Request, exc: Exception):
    logging.getLogger("suno").exception("unhandled error")
    return JSONResponse(status_code=500, content={"detail": {"code": "server_error", "message": "Something went wrong on the server. Please try again.", "retryable": True}})


for r in (auth.router, auth.me_router, voice_profiles.router, conversations.router, memories.router, reminders.router,
          privacy.router, media.router, speech.router):
    app.include_router(r)
app.include_router(ws.router)


@app.get("/health")
@app.get("/api/health")
def health():
    db_ok = True
    try:
        with engine.connect() as c:
            c.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001
        db_ok = False
    return {"status": "ok" if db_ok else "degraded", "database": db_ok, "version": VERSION, "app": s.app_name}


@app.get("/api/system/status")
def system_status():
    llm, stt = get_llm(), get_stt()
    ps = provider_status()
    return {
        "version": VERSION,
        "llm": {"name": llm.name, "configured": llm.is_configured()[0], "message": llm.is_configured()[1],
                "is_test_mode": llm.name == "rule_based"},
        "stt": {"name": stt.name, "configured": stt.is_configured()[0], "message": stt.is_configured()[1]},
        **ps,
        "limits": {"max_upload_mb": s.max_upload_mb, "max_audio_seconds": s.max_audio_seconds, "min_sample_seconds": s.min_sample_seconds},
    }
