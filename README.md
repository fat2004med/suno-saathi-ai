# Suno Saathi AI — سنو ساتھی

An Urdu-first personal voice assistant for Android. It has an everyday AI assistant, a **Voice Studio** for authorized voice profiles, and **Apno Se Baat**, where you can keep original voice memories of loved ones and, with consent, have conversations that are clearly labelled as AI simulations.

```
android-app/   React Native (TypeScript) app + Kotlin native modules
backend/       Python FastAPI server: auth, database, AI orchestration, voice pipeline
scripts/       Windows setup/run/build scripts, optional GPU voice-cloning server
docs/          SETUP, ARCHITECTURE, API, TROUBLESHOOTING, PRIVACY
*.bat          Double-click launchers for Windows
```

## Quick start (Windows 10)

1. Install **Python 3.12**, **Node.js 22 LTS** and **Android Studio**. Open Android Studio once and finish the setup wizard. Full steps are in [docs/SETUP.md](docs/SETUP.md).
2. Double-click **`SETUP.bat`**. If you have a free Groq key, paste it when asked; otherwise press Enter to start in test mode.
3. Double-click **`START_BACKEND.bat`**.
4. Connect your phone with a USB cable (with USB debugging turned on) and double-click **`START_ANDROID.bat`**. Or run **`BUILD_APK.bat`** to make an installable APK.

## What works without any paid service

| Feature | No key (test mode) | Free Groq key | + GPU voice server / ElevenLabs |
|---|---|---|---|
| Accounts, profiles, consent, permissions, privacy center | ✅ | ✅ | ✅ |
| Reminders, notes, offline commands (Urdu/Roman Urdu/English) | ✅ | ✅ | ✅ |
| Original voice memories (upload, record, play, download offline) | ✅ | ✅ | ✅ |
| AI conversations | basic rule-based replies | ✅ Llama 3.3 70B | ✅ |
| Server speech recognition (Whisper, Urdu) | phone recognizer | ✅ | ✅ |
| Urdu neural assistant voices (Uzma / Asad) | ✅ (internet needed) | ✅ | ✅ |
| Voice cloning | workflow runs, speech uses a standard voice labelled "not a clone" | same | ✅ real cloned voice |

Every AI-generated voice is labelled as AI. Personal Talk always shows an **AI SIMULATION** banner, never claims to be the real person, and does not invent memories. If a message suggests a risk of self-harm, the app stops the role-play and shows Pakistani helplines.

## Tests

- Backend: `cd backend && .venv\Scripts\python -m pytest` (43 tests)
- App: `cd android-app && npx tsc --noEmit && npx jest`

## Licence notes

The project code is yours. Check the licences of any third-party models you plug in: the official F5-TTS weights are **CC-BY-NC (non-commercial)**, and Coqui XTTS uses the **CPML (non-commercial)** licence. edge-tts uses an unofficial Microsoft endpoint. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
