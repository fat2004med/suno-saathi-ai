import numpy as np
from conftest import approved_profile, synth_speech_like, wav_bytes


def _profile(client, h, **kw):
    body = {"display_name": "Bhai", "relationship_label": "Bhai", "language": "ur", **kw}
    r = client.post("/api/voice-profiles", json=body, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def test_profile_crud_and_default_permissions(client, user):
    h = user["headers"]
    p = _profile(client, h)
    perms = {x["use_case"]: x["allowed"] for x in p["permissions"]}
    assert perms == {"personal_talk": True, "read_reminders": False, "read_explanations": False, "read_notes": False,
                     "public_sharing": False, "export_voice_model": False}
    assert p["consent_status"] == "missing" and p["status"] == "draft"
    r = client.patch(f"/api/voice-profiles/{p['id']}", json={"speaking_style": "Uses short sentences", "voice_settings": {"speed": 0.9}}, headers=h)
    assert r.json()["speaking_style"] == "Uses short sentences" and r.json()["voice_settings"]["speed"] == 0.9
    assert client.delete(f"/api/voice-profiles/{p['id']}", headers=h).status_code == 204
    assert client.get(f"/api/voice-profiles/{p['id']}", headers=h).status_code == 404


def test_sample_validation(client, user, good_wav, good_m4a):
    h = user["headers"]
    pid = _profile(client, h)["id"]
    up = lambda name, data: client.post(f"/api/voice-profiles/{pid}/samples", files={"file": (name, data, "audio/wav")}, headers=h)
    assert up("a.txt", b"hello").json()["detail"]["code"] == "unsupported_format"
    assert up("a.wav", b"").json()["detail"]["code"] == "empty_file"
    assert up("a.wav", b"RIFF....not really a wav file at all").json()["detail"]["code"] in ("unreadable", "corrupted", "no_audio")
    assert up("silent.wav", wav_bytes(np.zeros(22050 * 3, dtype=np.float32))).json()["detail"]["code"] == "silent"
    r = up("short.wav", wav_bytes(synth_speech_like(1.0)))
    assert r.status_code == 201 and r.json()["quality_issues"]  # accepted but flagged
    r = up("good.wav", good_wav)
    assert r.status_code == 201
    j = r.json()
    assert j["duration_s"] > 7 and j["quality_score"] > 50
    r = up("good.m4a", good_m4a)
    assert r.status_code == 201, r.text
    assert len(client.get(f"/api/voice-profiles/{pid}/samples", headers=h).json()) == 3


def test_consent_rules(client, user, good_wav):
    h = user["headers"]
    pid = _profile(client, h)["id"]
    client.post(f"/api/voice-profiles/{pid}/samples", files={"file": ("g.wav", good_wav, "audio/wav")}, headers=h)
    # processing without consent is blocked
    assert client.post(f"/api/voice-profiles/{pid}/process", headers=h).json()["detail"]["code"] == "consent_required"
    base = {"owns_or_permitted": True, "no_misuse_pledge": True}
    r = client.post(f"/api/voice-profiles/{pid}/consent", json={**base, "speaker_status": "self", "no_misuse_pledge": False}, headers=h)
    assert r.status_code == 400
    r = client.post(f"/api/voice-profiles/{pid}/consent", json={**base, "speaker_status": "deceased"}, headers=h)
    assert r.status_code == 400  # needs legal/family authorization
    r = client.post(f"/api/voice-profiles/{pid}/consent", json={**base, "speaker_status": "living_other", "speaker_consented": True,
                                                               "consenting_person_name": "Bilal"}, headers=h)
    assert r.json()["detail"]["code"] == "consent_statement_required"
    stmt = client.post(f"/api/voice-profiles/{pid}/samples", files={"file": ("c.wav", good_wav, "audio/wav")},
                       data={"is_consent_statement": "true", "transcript": "Main Bilal ijazat deta hoon"}, headers=h).json()
    r = client.post(f"/api/voice-profiles/{pid}/consent", json={**base, "speaker_status": "living_other", "speaker_consented": True,
                                                               "consenting_person_name": "Bilal", "consent_statement_sample_id": stmt["id"]}, headers=h)
    assert r.status_code == 201 and r.json()["verification_level"] == "recorded_statement"
    assert client.get(f"/api/voice-profiles/{pid}", headers=h).json()["consent_status"] == "verified"
    # the consent statement is not counted as a voice sample
    assert client.get(f"/api/voice-profiles/{pid}", headers=h).json()["sample_count"] == 1


def test_processing_preview_approve_permissions(client, user, good_wav):
    h = user["headers"]
    pid = approved_profile(client, user, good_wav)
    p = client.get(f"/api/voice-profiles/{pid}", headers=h).json()
    assert p["status"] == "approved" and p["provider"] == "test" and p["quality_score"] > 0
    prev = client.post(f"/api/voice-profiles/{pid}/preview", json={}, headers=h)
    assert prev.status_code == 200
    a = prev.json()
    assert a["is_ai_generated"] and not a["is_clone"] and "not the real person" in a["label"]
    media = client.get(a["url"])
    assert media.status_code == 200 and media.headers["x-ai-generated"] == "true" and len(media.content) > 1000

    # new use case needs a preview first
    r = client.patch(f"/api/voice-profiles/{pid}/permissions", json={"permissions": {"read_reminders": True}}, headers=h)
    assert r.json()["detail"]["code"] == "preview_required"
    speak = client.post("/api/speech/speak", json={"text": "Dawai ka waqt", "profile_id": pid, "use_case": "read_reminders"}, headers=h)
    assert speak.status_code == 403
    client.post(f"/api/voice-profiles/{pid}/preview", json={"use_case": "read_reminders", "text": "Reminder preview"}, headers=h)
    r = client.patch(f"/api/voice-profiles/{pid}/permissions", json={"permissions": {"read_reminders": True}}, headers=h)
    assert r.status_code == 200
    speak = client.post("/api/speech/speak", json={"text": "Dawai ka waqt", "profile_id": pid, "use_case": "read_reminders"}, headers=h)
    assert speak.status_code == 200, speak.text
    # other use cases are not implicitly authorized
    assert client.post("/api/speech/speak", json={"text": "x", "profile_id": pid, "use_case": "read_notes"}, headers=h).status_code == 403
    # public sharing is locked
    r = client.patch(f"/api/voice-profiles/{pid}/permissions", json={"permissions": {"public_sharing": True}}, headers=h)
    assert r.status_code == 403
    # export disabled by default; enable (after preview) and download via signed link
    assert client.get(f"/api/voice-profiles/{pid}/export", headers=h).status_code == 403
    assert client.get(f"/api/voice-profiles/{pid}/export-link", headers=h).status_code == 403
    client.post(f"/api/voice-profiles/{pid}/preview", json={"use_case": "export_voice_model"}, headers=h)
    client.patch(f"/api/voice-profiles/{pid}/permissions", json={"permissions": {"export_voice_model": True}}, headers=h)
    link = client.get(f"/api/voice-profiles/{pid}/export-link", headers=h).json()["url"]
    z = client.get(link)
    assert z.status_code == 200 and z.content[:2] == b"PK"
    assert client.get(link.replace(pid, "x" * 32)).status_code == 403


def test_permissions_do_not_cross_profiles(client, user, good_wav):
    h = user["headers"]
    a = approved_profile(client, user, good_wav, "Mama", "Mama")
    b = approved_profile(client, user, good_wav, "Baba", "Baba")
    client.post(f"/api/voice-profiles/{a}/preview", json={"use_case": "read_notes", "text": "x"}, headers=h)
    client.patch(f"/api/voice-profiles/{a}/permissions", json={"permissions": {"read_notes": True}}, headers=h)
    assert client.post("/api/speech/speak", json={"text": "x", "profile_id": a, "use_case": "read_notes"}, headers=h).status_code == 200
    assert client.post("/api/speech/speak", json={"text": "x", "profile_id": b, "use_case": "read_notes"}, headers=h).status_code == 403


def test_revoke_consent_blocks_generation(client, user, good_wav):
    h = user["headers"]
    pid = approved_profile(client, user, good_wav)
    r = client.post(f"/api/voice-profiles/{pid}/consent/revoke", headers=h)
    assert r.json()["consent_status"] == "revoked" and r.json()["status"] == "draft"
    r = client.post("/api/conversations", json={"kind": "personal_talk", "profile_id": pid}, headers=h)
    assert r.status_code == 403


def test_photo_upload_validation(client, user):
    h = user["headers"]
    pid = _profile(client, h)["id"]
    assert client.post(f"/api/voice-profiles/{pid}/photo", files={"file": ("x.jpg", b"not an image", "image/jpeg")}, headers=h).status_code == 400
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
    r = client.post(f"/api/voice-profiles/{pid}/photo", files={"file": ("x.png", png, "image/png")}, headers=h)
    assert r.status_code == 200 and r.json()["has_photo"]
