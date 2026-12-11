from conftest import approved_profile


def _conv(client, h, **kw):
    r = client.post("/api/conversations", json={"kind": "assistant", **kw}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _say(client, h, cid, text, **kw):
    r = client.post(f"/api/conversations/{cid}/messages", json={"text": text, "client_now": "2026-12-11T22:00:00", **kw}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def test_assistant_intents(client, user):
    h = user["headers"]
    cid = _conv(client, h)
    t = _say(client, h, cid, "Kal subah 8 baje mujhe reminder dena")
    assert t["intent"]["name"] == "create_reminder" and t["intent"]["needs_confirmation"]
    assert t["intent"]["data"]["due_at"] == "2026-12-12T08:00"
    assert "Confirm" in t["reply"]["text"]  # does not claim it was done
    t = _say(client, h, cid, "calculate 12 * 7")
    assert t["intent"]["name"] == "calculate" and "84" in t["reply"]["text"]
    t = _say(client, h, cid, "note karo: doodh aur anday lana hai")
    assert t["intent"]["name"] == "create_note"
    notes = client.get("/api/notes", headers=h).json()
    assert any("doodh" in n["content"] for n in notes)
    t = _say(client, h, cid, "voice studio kholo")
    assert t["intent"] == {"name": "navigate", "data": {"target": "voice_studio"}, "needs_confirmation": False}
    t = _say(client, h, cid, "What time is it?")
    assert t["intent"]["name"] == "time"
    assert t["audio"] is not None and t["audio"]["label"] == "AI assistant voice"


def test_chat_emotion_and_test_mode_notice(client, user):
    h = user["headers"]
    cid = _conv(client, h)
    t = _say(client, h, cid, "Main aaj thori pareshan hoon, mujh se baat karo")
    assert t["emotion"]["label"] == "stress" and t["emotion"]["confidence"] < 1
    assert t["reply"]["language"] == "roman_ur"
    assert any("Test mode" in n for n in t["notices"])
    # disable emotional analysis
    client.patch("/api/users/me/settings", json={"emotional_analysis_enabled": False}, headers=h)
    t = _say(client, h, cid, "Main bohat udaas hoon")
    assert t["emotion"] is None
    detail = client.get(f"/api/conversations/{cid}", headers=h).json()
    assert len(detail["messages"]) == 4


def test_crisis_response(client, user, good_wav):
    h = user["headers"]
    pid = approved_profile(client, user, good_wav)
    cid = client.post("/api/conversations", json={"kind": "personal_talk", "profile_id": pid}, headers=h).json()["id"]
    t = _say(client, h, cid, "I want to end my life")
    assert t["reply"]["safety_flag"] == "crisis"
    assert "1166" in t["reply"]["text"] and "0311-7786264" in t["reply"]["text"]
    assert t["ai_label"] == "AI assistant"  # not the loved one's simulated voice
    assert t["audio"]["label"] == "AI assistant voice"


def test_personal_talk(client, user, good_wav):
    h = user["headers"]
    pid = approved_profile(client, user, good_wav)
    r = client.post("/api/conversations", json={"kind": "personal_talk", "profile_id": pid}, headers=h)
    assert r.status_code == 201
    c = r.json()
    assert c["profile_name"] == "Mama"
    t = _say(client, h, c["id"], "Mama, aaj mera dil bohat udaas hai")
    assert "not the real person" in t["ai_label"]
    assert t["emotion"]["label"] == "sadness"
    assert t["audio"]["is_ai_generated"] and "Mama" in t["audio"]["label"]
    assert t["intent"] is None  # no assistant actions inside Personal Talk
    client.post(f"/api/conversations/{c['id']}/end", headers=h)
    assert client.post(f"/api/conversations/{c['id']}/messages", json={"text": "hi"}, headers=h).status_code == 409


def test_personal_talk_requires_approved_profile(client, user):
    h = user["headers"]
    pid = client.post("/api/voice-profiles", json={"display_name": "Behn"}, headers=h).json()["id"]
    r = client.post("/api/conversations", json={"kind": "personal_talk", "profile_id": pid}, headers=h)
    assert r.status_code == 403


def test_history_off(client, user):
    h = user["headers"]
    client.patch("/api/users/me/settings", json={"save_conversations": False}, headers=h)
    cid = _conv(client, h)
    t = _say(client, h, cid, "Hello")
    assert t["reply"]["id"]
    assert client.get(f"/api/conversations/{cid}", headers=h).json()["messages"] == []


def test_voice_turn_without_stt_is_explained(client, user, good_wav):
    h = user["headers"]
    cid = _conv(client, h)
    r = client.post(f"/api/conversations/{cid}/audio", files={"file": ("t.wav", good_wav, "audio/wav")}, headers=h)
    assert r.status_code == 503 and r.json()["detail"]["code"] == "stt_unavailable"


def test_websocket_turn(client, user):
    h = user["headers"]
    cid = _conv(client, h)
    token = h["Authorization"].split()[1]
    with client.websocket_connect(f"/ws/conversations/{cid}?token={token}") as ws:
        assert ws.receive_json()["type"] == "ready"
        ws.send_json({"type": "text", "text": "Assalam o Alaikum", "want_audio": False})
        events = [ws.receive_json(), ws.receive_json()]
        assert events[-1]["type"] == "reply"
        assert events[-1]["turn"]["reply"]["text"]
