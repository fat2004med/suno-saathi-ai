# Privacy, consent and safety

Suno Saathi AI handles very personal audio. This document describes what the software does. It is not legal advice; check the laws that apply to you, especially before using another person's voice.

## Where data lives

- **Your laptop/server:** database (`backend/data/suno_saathi.db`) and private files (`backend/data/storage/<user-id>/…`). Files are never served from a public folder. The app gets them through links that expire after 5 minutes.
- **Phone:** login tokens are stored in Android Keystore-backed secure storage. Cached lists, local reminders and notes, and recordings you chose to download all stay in app-private storage. Android backup and device transfer are switched off for app data.
- **AI providers (only if you configure them):** the text of your messages goes to the LLM provider (e.g. Groq). Audio for transcription goes to the STT provider. Reply text goes to edge-tts. Reference audio goes to the cloning provider you choose. Read their privacy terms. In test mode nothing leaves your laptop.
- Your voice samples are **never used for model training** unless you separately switch on "Allow my voice samples to be used for model training" in Settings. This project contains no training code.

## Optional encryption at rest

Install `cryptography` and set `STORAGE_ENCRYPTION_KEY` in `backend/.env` to encrypt all new audio files. Keep the key safe: if you lose it, the files cannot be recovered.

## Consent rules (enforced by the server)

| Voice belongs to | Required before processing |
|---|---|
| You | You own the recordings and promise not to misuse them |
| A living person | Their explicit consent, their name, **and a recorded consent statement in their own voice** |
| A person who has passed away | Legal and family authorization, plus the authorizer's name and relationship |

Every confirmation is saved with a timestamp and IP address in `consent_records`. Revoking consent immediately blocks generation and deletes the prepared voice, both locally and at the provider.

## Honesty rules (built into prompts and UI)

- Generated speech is always labelled AI-generated: in the UI, in API responses and in HTTP headers.
- Personal Talk shows an "AI SIMULATION" banner and the AI says it is not the real person.
- The AI uses only information you supplied. It does not invent memories, opinions or feelings.
- It never suggests that someone who has died is alive, watching, or speaking from beyond death.
- It does not try to keep you talking, and it encourages real-world support.

## Safety

Messages are checked for crisis language in Urdu, Roman Urdu and English, both on the server and on the phone (offline). If a message matches, the simulated conversation stops and the AI assistant replies with these helplines, checked December 2026:

- Emergency (Rescue) 1122 · Police 15
- National Mental Health Helpline 1166
- Umang Pakistan (24/7) 0311-7786264
- Rozan Counseling Helpline 0800-22-444

Update `backend/app/ai/safety.py` and `android-app/src/utils/safety.ts` if any number changes.

## Retention and deletion

- Generated audio is deleted automatically after `GENERATED_AUDIO_RETENTION_DAYS` (default 30), checked at each backend start.
- The Privacy Center lets you view everything, delete recordings, profiles, generated audio and conversations, and delete your whole account. Deletion removes database rows and files immediately and asks the cloning provider to delete the voice.
- **Backups:** this project makes no backups. If you copy `backend/data` yourself, delete those copies as well. Your AI providers keep data according to their own policies.
- The audit log records sensitive actions (consent, processing, exports, deletions). It is deleted with your account; only an anonymous "account deleted" entry remains.

## Security summary

bcrypt password hashing · short-lived JWT access tokens plus rotating refresh tokens tied to revocable device sessions · per-IP rate limiting (stricter on login) · request validation on every endpoint · SQLAlchemy parameterized queries · upload size, type and content validation · ownership checks on every resource · signed media links · audit log · no API keys in the app. **For use over the internet, put the backend behind HTTPS** (for example Caddy or Cloudflare Tunnel) and set `ENVIRONMENT=production` with a strong `JWT_SECRET`.
