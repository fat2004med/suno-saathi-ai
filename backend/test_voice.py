"""Quick voice check. Run:  .venv\Scripts\python test_voice.py
Creates data\voice_test_*.wav/mp3 so you can listen on the laptop and see which
voice engine actually worked (Gemini, edge-tts, or an error)."""
import asyncio
from pathlib import Path

from app.core.config import get_settings
from app.voice.providers import get_standard_tts

SAMPLES = {
    "urdu": ("ur", "السلام علیکم! میں ساتھی ہوں۔ آج آپ کا دن کیسا گزرا؟"),
    "roman_urdu": ("roman_ur", "Assalam o Alaikum! Main Saathi hoon. Aaj aap ka din kaisa guzra?"),
    "english": ("en", "Hello! I am Saathi, your personal assistant."),
}


async def main():
    s = get_settings()
    tts = get_standard_tts()
    print(f"TTS_PROVIDER = {s.tts_provider}  ({tts.is_configured()[1]})")
    out = Path(__file__).parent / "data"
    out.mkdir(exist_ok=True)
    for name, (lang, text) in SAMPLES.items():
        try:
            r = await tts.synthesize_speech(text, language=lang)
            f = out / f"voice_test_{name}.{'wav' if 'wav' in r.mime_type else 'mp3'}"
            f.write_bytes(r.audio)
            print(f"[ OK ] {name:11s} engine={r.provider:9s} voice={r.voice_label}  ->  {f}")
        except Exception as e:  # noqa: BLE001
            print(f"[FAIL] {name:11s} {getattr(e, 'message', e)}")


asyncio.run(main())
