# Architecture

```
┌──────────────── Android phone ────────────────┐        ┌──────────── Laptop / server ─────────────┐        ┌─── Cloud / GPU (optional) ───┐
│ React Native (TypeScript) UI, 27 screens        │  HTTP  │ FastAPI (Python)                          │ HTTPS  │ Groq: LLM + Whisper (free)     │
│ Zustand stores · AsyncStorage offline cache     │ ─────► │  auth (JWT, rotating refresh tokens)      │ ─────► │ Microsoft edge-tts voices      │
│ Keychain (Android Keystore) for tokens          │  + WS  │  conversation engine                      │        │ Self-hosted F5-TTS server      │
│ Kotlin modules:                                 │        │   language → safety → emotion → intent    │        │ ElevenLabs (paid)              │
│  SaathiAudio   record AAC, play, download       │        │   → LLM → TTS/clone → labelled audio      │        └────────────────────────────────┘
│  SaathiSpeech  on-device STT + TTS, hands-free  │        │  voice pipeline (PyAV decode, VAD,        │
│  SaathiReminders AlarmManager + notifications   │        │   quality score, reference prep)          │
│ Offline assistant (intent parser, safety)       │        │  SQLite/PostgreSQL via SQLAlchemy+Alembic │
└─────────────────────────────────────────────────┘        │  private file storage + signed links      │
                                                           └───────────────────────────────────────────┘
```

## Design decisions

- **Hybrid processing.** The phone handles recording, playback, the UI, reminders and offline commands. The backend handles orchestration and secrets. Heavy AI runs in the cloud or on an optional GPU server, so nothing heavy runs on the i5/UHD 620 laptop. The backend uses about 150 MB of RAM.
- **Provider adapters** (`backend/app/ai/llm.py`, `speech/stt.py`, `voice/providers.py`). Each AI service sits behind a small interface (`generate`, `transcribe`, `create_voice_profile`, `validate_voice_sample`, `generate_preview`, `synthesize_speech`, `delete_voice_profile`, `get_processing_status`), and you switch between them in `.env`. Failures raise `ProviderError`, which the API turns into a friendly, retryable message. The conversation engine falls back to the offline rule-based model and tells the user it did.
- **No fake success.** A reminder is only reported as scheduled after Android confirms the alarm. If an assistant reply needs an action, the app asks you to confirm before doing it. If a provider has no key, the app shows a "test mode" badge.
- **Honest AI labelling.** `AudioOut.label`, the `X-AI-Generated` HTTP header, the `AISimulationBanner` and message badges all mark generated content. Original recordings are served with `X-AI-Generated: false` and kept in a separate table and folder.
- **Consent model.** `consent_records` store who authorized a voice, how (self-declared, or verified with a recorded consent statement from a living speaker), when, and from which IP address. Processing, previews and speech all check for active consent. Revoking consent deletes the prepared reference and the provider voice.
- **Permissions per profile** (`voice_profile_permissions`). Personal Talk is on by default once a profile is approved. Other uses need a preview first and an explicit opt-in. Public sharing is locked off. Permissions never carry over between profiles.

## Backend layout

| Folder | Contents |
|---|---|
| `app/api` | Routers: auth/users, voice-profiles, conversations, memories+notes, reminders, privacy, media (signed links), speech, WebSocket |
| `app/ai` | Language detection, emotion signals, crisis safety, intent parsing, prompts, LLM adapters |
| `app/speech` | STT adapters (OpenAI-compatible Whisper, faster-whisper, disabled) |
| `app/voice` | Audio decoding/validation/VAD/quality and TTS/cloning adapters |
| `app/services` | Storage, audit log, profile rules, speech generation, background processing |
| `app/conversations` | Turn pipeline |
| `migrations` | Alembic migrations (applied automatically at start-up) |

## Database (17 tables)

`users`, `user_settings`, `device_sessions`, `voice_profiles`, `voice_profile_permissions`, `consent_records`, `voice_samples`, `voice_processing_jobs`, `generated_audio`, `original_recordings`, `memory_notes`, `conversations`, `conversation_messages`, `conversation_profiles`, `reminders`, `notifications`, `audit_logs`.

Every private row has an `owner_id` foreign key with `ON DELETE CASCADE`. Every lookup checks ownership, and requests for another user's IDs return 404 so nothing can be enumerated. Indexes cover owner and time columns.

## Voice-processing pipeline (`services/processing.py`)

1. Receive the upload (size-capped streaming read).
2. Validate it: extension, decodable, not empty, not silent, duration limits.
3. Decode with PyAV to 16 kHz mono and normalize.
4. Detect speech with an energy VAD (adaptive noise floor, gap filling).
5. Remove silence and noise, and pick the best sample by quality score.
6. Prepare a 5–15 s reference at −20 dBFS.
7. Create or configure the provider voice (zero-shot reference or provider voice ID).
8. Store everything privately.
9. Run a test synthesis to produce a preview.
10. Wait for the user to approve or discard.

## Android limitations (stated plainly)

- **Hands-free / wake word:** Android restricts background microphone use. Hands-free mode uses the phone's recognizer in a loop with a visible foreground-service notification and a Stop button. It works best while the app is open, uses more battery, and may be stopped by the system. Tap-to-talk is always available. openWakeWord (ONNX) can be added later as a native module.
- **Offline speech recognition** depends on the phone having offline language packs installed. Urdu availability varies by device.
- **Reminders** use exact alarms when Android allows them. Otherwise they arrive within a few minutes of the set time. Reminders spoken in a loved one's voice are played when you tap "Read" (this needs the server). The notification itself is text.

## Third-party licences and services

React Native (MIT), React Navigation (MIT), Zustand (MIT), react-native-keychain (MIT), FastAPI (MIT), SQLAlchemy (MIT), Alembic (MIT), PyAV (BSD) with bundled FFmpeg (LGPL), edge-tts (LGPL-3; uses an unofficial Microsoft service), Groq API (free tier, terms apply), F5-TTS code (MIT; **official weights CC-BY-NC**), ElevenLabs (commercial).
