"""Create/upgrade the database. Used by scripts/setup_windows.ps1.

    python init_db.py           # apply migrations
    python init_db.py --check   # also print provider configuration
"""
import sys

from app.core.config import get_settings
from app.core.database import init_db

if __name__ == "__main__":
    s = get_settings()
    init_db()
    print(f"[ok] Database ready: {s.database_url}")
    print(f"[ok] Private storage: {s.storage_dir}")
    if "--check" in sys.argv:
        from app.ai.llm import get_llm
        from app.speech.stt import get_stt
        from app.voice.providers import provider_status

        llm, stt = get_llm(), get_stt()
        print(f"[{'ok' if llm.is_configured()[0] else '!!'}] LLM: {llm.name} - {llm.is_configured()[1]}")
        print(f"[{'ok' if stt.is_configured()[0] else '--'}] Speech-to-text: {stt.name} - {stt.is_configured()[1]}")
        ps = provider_status()
        print(f"[{'ok' if ps['tts']['configured'] else '--'}] Assistant voice: {ps['tts']['name']} - {ps['tts']['message']}")
        print(f"[{'ok' if ps['clone']['configured'] else '!!'}] Voice cloning: {ps['clone']['name']} - {ps['clone']['message']}")
        if llm.name == "rule_based":
            print("     TEST MODE: add a free LLM key in backend/.env for real AI conversations (see docs/SETUP.md).")
