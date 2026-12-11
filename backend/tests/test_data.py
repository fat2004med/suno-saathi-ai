"""Memories, notes, reminders, privacy/deletion and user isolation."""
from conftest import approved_profile

from app.services import storage


def test_memories_and_notes(client, user, good_m4a):
    h = user["headers"]
    pid = client.post("/api/voice-profiles", json={"display_name": "Baba"}, headers=h).json()["id"]
    r = client.post("/api/memories", files={"file": ("eid.m4a", good_m4a, "audio/mp4")},
                    data={"title": "Eid message", "description": "Baba's Eid dua", "recorded_on": "2019-06-05", "profile_id": pid}, headers=h)
    assert r.status_code == 201, r.text
    rec = r.json()
    assert rec["duration_s"] > 4 and rec["kind"] == "original_recording"
    assert len(client.get("/api/memories?q=eid", headers=h).json()) == 1
    assert client.get("/api/memories?q=wedding", headers=h).json() == []
    n = client.post("/api/notes", json={"content": "Recorded at home", "recording_id": rec["id"]}, headers=h)
    assert n.status_code == 201
    assert client.get(f"/api/memories/{rec['id']}", headers=h).json()["notes"][0]["content"] == "Recorded at home"
    link = client.get(f"/api/media/recording/{rec['id']}/link", headers=h).json()["url"]
    m = client.get(link)
    assert m.status_code == 200 and m.headers["x-ai-generated"] == "false" and m.content == good_m4a  # original, untouched
    bad = link.replace("recording/", "generated/")
    assert client.get(bad).status_code == 403
    assert client.delete(f"/api/memories/{rec['id']}", headers=h).status_code == 204
    assert client.get(f"/api/memories/{rec['id']}", headers=h).status_code == 404


def test_reminders(client, user):
    h = user["headers"]
    body = {"title": "Assignment submit", "due_at": "2026-12-12T09:00:00", "recurrence": "none", "client_id": "local-1"}
    r = client.post("/api/reminders", json=body, headers=h)
    assert r.status_code == 201
    rid = r.json()["id"]
    assert client.post("/api/reminders", json=body, headers=h).json()["id"] == rid  # idempotent sync
    assert client.patch(f"/api/reminders/{rid}", json={"completed": True}, headers=h).json()["completed_at"]
    assert client.get("/api/reminders", headers=h).json() == []
    assert len(client.get("/api/reminders?include_completed=true", headers=h).json()) == 1
    p = client.get("/api/reminders/parse", params={"text": "remind me tomorrow at 9 pm to call Ali", "client_now": "2026-12-11T10:00:00"}, headers=h).json()
    assert p["due_at"] == "2026-12-12T21:00" and not p["ambiguous"]
    assert client.delete(f"/api/reminders/{rid}", headers=h).status_code == 204


def test_user_isolation(client, user, other_user, good_wav, good_m4a):
    h, o = user["headers"], other_user["headers"]
    pid = approved_profile(client, user, good_wav)
    rec = client.post("/api/memories", files={"file": ("a.m4a", good_m4a, "audio/mp4")}, data={"title": "x"}, headers=h).json()
    rem = client.post("/api/reminders", json={"title": "x", "due_at": "2026-12-12T09:00:00"}, headers=h).json()
    conv = client.post("/api/conversations", json={"kind": "assistant"}, headers=h).json()
    assert client.get(f"/api/voice-profiles/{pid}", headers=o).status_code == 404
    assert client.get(f"/api/voice-profiles/{pid}/samples", headers=o).status_code == 404
    assert client.post(f"/api/voice-profiles/{pid}/preview", json={}, headers=o).status_code == 404
    assert client.delete(f"/api/voice-profiles/{pid}", headers=o).status_code == 404
    assert client.post("/api/conversations", json={"kind": "personal_talk", "profile_id": pid}, headers=o).status_code == 404
    assert client.post("/api/speech/speak", json={"text": "x", "profile_id": pid}, headers=o).status_code == 404
    assert client.get(f"/api/memories/{rec['id']}", headers=o).status_code == 404
    assert client.get(f"/api/media/recording/{rec['id']}/link", headers=o).status_code == 404
    assert client.patch(f"/api/reminders/{rem['id']}", json={"title": "hacked"}, headers=o).status_code == 404
    assert client.get(f"/api/conversations/{conv['id']}", headers=o).status_code == 404
    assert client.get("/api/voice-profiles", headers=o).json() == []
    # a media token issued to user A cannot be replayed for another resource
    link = client.get(f"/api/media/recording/{rec['id']}/link", headers=h).json()["url"]
    token = link.split("token=")[1]
    assert client.get(f"/api/media/recording/someoneelse?token={token}").status_code == 403


def test_privacy_dashboard_and_account_deletion(client, user, good_wav):
    h = user["headers"]
    pid = approved_profile(client, user, good_wav)
    cid = client.post("/api/conversations", json={"kind": "personal_talk", "profile_id": pid}, headers=h).json()["id"]
    client.post(f"/api/conversations/{cid}/messages", json={"text": "Salam"}, headers=h)
    d = client.get("/api/privacy/data", headers=h).json()
    assert d["counts"]["voice_profiles"] == 1 and d["counts"]["generated_audio"] >= 2 and d["storage_bytes"] > 0
    assert any(a["action"] == "consent.record" for a in client.get("/api/privacy/audit-log", headers=h).json())
    assert client.delete("/api/privacy/generated-audio", headers=h).status_code == 204
    assert client.get("/api/privacy/data", headers=h).json()["counts"]["generated_audio"] == 0
    assert client.delete("/api/privacy/conversations", headers=h).status_code == 204
    exp = client.get("/api/privacy/export", headers=h)
    assert exp.status_code == 200 and "password_hash" not in exp.text
    r = client.request("DELETE", "/api/privacy/account", json={"password": "wrong", "confirm": "DELETE"}, headers=h)
    assert r.status_code == 400
    r = client.request("DELETE", "/api/privacy/account", json={"password": user["password"], "confirm": "DELETE"}, headers=h)
    assert r.status_code == 204
    assert client.post("/api/auth/login", json={"email": user["email"], "password": user["password"]}).status_code == 401
    assert storage.usage_bytes(user["id"]) == 0
