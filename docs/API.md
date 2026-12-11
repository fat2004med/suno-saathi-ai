# Suno Saathi AI — API reference

Base URL: `http://<laptop>:8000`. Interactive docs (try requests in the browser): `http://127.0.0.1:8000/docs`.
Full machine-readable spec: [`openapi.json`](openapi.json).

**Authentication:** `Authorization: Bearer <access_token>` on every private endpoint. Access tokens last 30 minutes; 
refresh with `POST /api/auth/refresh` (refresh tokens rotate on every use). Audio and photos are never public: 
they are served only through short-lived signed links (`/api/media/{kind}/{id}?token=...`, 5 minutes).

**Errors** always look like `{"detail": {"code": "...", "message": "human readable", "retryable": bool}}`.

## auth

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/auth/register` | Register |
| POST | `/api/auth/login` | Login |
| POST | `/api/auth/refresh` | Refresh |
| POST | `/api/auth/logout` | Logout |
| POST | `/api/auth/password-reset/request` | Password Reset Request |
| POST | `/api/auth/password-reset/confirm` | Password Reset Confirm |

## users

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/users/me` | Me |
| PATCH | `/api/users/me` | Update Me |
| POST | `/api/users/me/password` | Change Password |
| GET | `/api/users/me/settings` | Get Settings |
| PATCH | `/api/users/me/settings` | Patch Settings |
| GET | `/api/users/me/sessions` | Sessions |
| DELETE | `/api/users/me/sessions/{session_id}` | Revoke Session |

## voice-profiles

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/voice-profiles` | Create Profile |
| GET | `/api/voice-profiles` | List Profiles |
| GET | `/api/voice-profiles/{profile_id}` | Get Profile |
| PATCH | `/api/voice-profiles/{profile_id}` | Update Profile |
| DELETE | `/api/voice-profiles/{profile_id}` | Delete Profile |
| POST | `/api/voice-profiles/{profile_id}/photo` | Upload Photo |
| POST | `/api/voice-profiles/{profile_id}/samples` | Upload Sample |
| GET | `/api/voice-profiles/{profile_id}/samples` | List Samples |
| DELETE | `/api/voice-samples/{sample_id}` | Delete Sample |
| POST | `/api/voice-profiles/{profile_id}/consent` | Give Consent |
| GET | `/api/voice-profiles/{profile_id}/consent` | List Consent |
| POST | `/api/voice-profiles/{profile_id}/consent/revoke` | Revoke Consent |
| POST | `/api/voice-profiles/{profile_id}/process` | Process |
| GET | `/api/processing-jobs/{job_id}` | Job Status |
| GET | `/api/voice-profiles/{profile_id}/jobs/latest` | Latest Job |
| POST | `/api/voice-profiles/{profile_id}/preview` | Preview |
| GET | `/api/voice-profiles/{profile_id}/permissions` | Get Permissions |
| PATCH | `/api/voice-profiles/{profile_id}/permissions` | Patch Permissions |
| GET | `/api/voice-profiles/{profile_id}/export-link` | Export Link |
| GET | `/api/voice-profiles/{profile_id}/export-file` | Export File |
| GET | `/api/voice-profiles/{profile_id}/export` | Export Profile |

## conversations

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/conversations` | Create |
| GET | `/api/conversations` | List |
| GET | `/api/conversations/{conversation_id}` | Get |
| DELETE | `/api/conversations/{conversation_id}` | Delete |
| POST | `/api/conversations/{conversation_id}/messages` | Send Message |
| DELETE | `/api/conversations/{conversation_id}/messages` | Clear |
| POST | `/api/conversations/{conversation_id}/audio` | Voice turn: speech-to-text on the server, then the normal text pipeline. |
| POST | `/api/conversations/{conversation_id}/end` | End |

## memories

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/memories` | Upload Memory |
| GET | `/api/memories` | List Memories |
| GET | `/api/memories/{rid}` | Get Memory |
| PATCH | `/api/memories/{rid}` | Update Memory |
| DELETE | `/api/memories/{rid}` | Delete Memory |
| POST | `/api/notes` | Create Note |
| GET | `/api/notes` | List Notes |
| PATCH | `/api/notes/{nid}` | Update Note |
| DELETE | `/api/notes/{nid}` | Delete Note |

## reminders

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/reminders` | Create |
| GET | `/api/reminders` | List |
| GET | `/api/reminders/parse` | Parse |
| PATCH | `/api/reminders/{rid}` | Patch |
| DELETE | `/api/reminders/{rid}` | Delete |

## privacy

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/privacy/data` | Data Summary |
| GET | `/api/privacy/consents` | Consents |
| GET | `/api/privacy/audit-log` | Audit Log |
| GET | `/api/privacy/export` | Machine-readable copy of personal data (audio files are downloadable individually). |
| DELETE | `/api/privacy/recordings/{rid}` | Delete Recording |
| DELETE | `/api/privacy/voice-profiles/{pid}` | Delete Voice Profile |
| DELETE | `/api/privacy/generated-audio` | Delete Generated |
| DELETE | `/api/privacy/conversations` | Delete Conversations |
| DELETE | `/api/privacy/account` | Delete Account |

## media

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/media/{kind}/{rid}/link` | Get Link |
| GET | `/api/media/{kind}/{rid}` | Stream |

## speech

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/speech/transcribe` | Transcribe |
| POST | `/api/speech/speak` | Read text aloud with the assistant voice or a separately authorized profile |

## system

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Health |
| GET | `/health` | Health |
| GET | `/api/system/status` | System Status |

## WebSocket

`ws://<host>:8000/ws/conversations/{conversation_id}?token=<access_token>`

Client → server: `{"type":"text","text":"...","want_audio":true}` · `{"type":"audio","data":"<base64 m4a>","filename":"turn.m4a"}` · `{"type":"ping"}`

Server → client events: `ready`, `status` (`transcribing`/`thinking`), `transcript`, `reply` (full turn object), `error`, `pong`.
