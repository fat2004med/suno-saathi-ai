"""Conversation orchestration: language -> safety -> emotion -> intent -> LLM -> TTS."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.emotion import detect_signals
from app.ai.intent import detect_intent
from app.ai.language import detect_language, resolve_reply_language
from app.ai.llm import ChatMessage, RuleBasedLLM, get_llm
from app.ai.prompts import assistant_prompt, companion_prompt
from app.ai.safety import crisis_response, is_crisis
from app.core.config import get_settings
from app.core.errors import ProviderError
from app.models import Conversation, ConversationMessage, MemoryNote, Reminder, User, VoiceProfile
from app.schemas.models import MessageOut, TurnOut
from app.security.auth import now_utc
from app.services.speech import try_speak

HISTORY_TURNS = 12

AI_LABEL_ASSISTANT = "AI assistant"


def ai_label_for(profile: VoiceProfile | None) -> str:
    if profile is None:
        return AI_LABEL_ASSISTANT
    return f"AI simulation using {profile.display_name}'s authorized voice — not the real person"


def _intent_reply(intent, lang: str, db: Session, user: User) -> str | None:
    d = intent.data
    ur, ro = lang == "ur", lang in ("roman_ur", "pa")
    if intent.name == "time":
        return f"ابھی {d['now']} ہوئے ہیں۔" if ur else (f"Abhi {d['now']} hue hain." if ro else f"It's {d['now']} now.")
    if intent.name == "date":
        return f"آج {d['today']} ہے۔" if ur else (f"Aaj {d['today']} hai." if ro else f"Today is {d['today']}.")
    if intent.name == "calculate":
        return f"{d['expression']} = {d['result']}"
    if intent.name == "create_reminder":
        when = d["due_at"].replace("T", " ")
        amb = " (please check the time)" if d.get("ambiguous") else ""
        if ur:
            return f"کیا میں یہ ریمائنڈر بنا دوں؟ «{d['title']}» — {when}{amb}۔ تصدیق کے لیے نیچے Confirm دبائیں۔"
        if ro:
            return f"Kya main yeh reminder bana doon? \"{d['title']}\" — {when}{amb}. Confirm karne ke liye neeche Confirm dabayein."
        return f"Shall I create this reminder? \"{d['title']}\" — {when}{amb}. Tap Confirm below to schedule it."
    if intent.name == "list_reminders":
        rows = db.scalars(
            select(Reminder).where(Reminder.owner_id == user.id, Reminder.completed.is_(False)).order_by(Reminder.due_at).limit(5)
        ).all()
        if not rows:
            return "آپ کا کوئی ریمائنڈر باقی نہیں۔" if ur else ("Aap ka koi reminder baqi nahi." if ro else "You have no pending reminders.")
        items = "; ".join(f"{r.title} — {r.due_at:%d %b %I:%M %p}" for r in rows)
        return ("آپ کے ریمائنڈرز: " if ur else "Aap ke reminders: " if ro else "Your reminders: ") + items
    if intent.name == "create_note":
        return None  # handled by caller (it creates the note and reports success)
    if intent.name == "navigate":
        return "ٹھیک ہے، کھول رہی ہوں۔" if ur else ("Theek hai, khol rahi hoon." if ro else "Okay, opening it.")
    return None


def _msg(conv: Conversation, role: str, text: str, **kw) -> ConversationMessage:
    import uuid

    base = {"language": "", "emotion": None, "safety_flag": None, "is_ai_generated": False, "provider": "", "audio_id": None}
    base.update(kw)
    return ConversationMessage(id=uuid.uuid4().hex, conversation_id=conv.id, role=role, text=text, created_at=now_utc(), **base)


async def handle_turn(
    db: Session,
    user: User,
    conv: Conversation,
    text: str,
    *,
    want_audio: bool = True,
    client_now: datetime | None = None,
    transcript_of_audio: bool = False,
) -> TurnOut:
    settings = user.settings
    profile: VoiceProfile | None = None
    if conv.kind == "personal_talk":
        link = conv.profile_links[0] if conv.profile_links else None
        profile = db.get(VoiceProfile, link.profile_id) if link else None

    detected = detect_language(text)
    lang = resolve_reply_language(detected, conv.language or settings.preferred_language)
    notices: list[str] = []

    emotion = None
    if settings.emotional_analysis_enabled:
        sig = detect_signals(text)
        if sig.label != "neutral":
            emotion = sig

    user_msg = _msg(conv, "user", text, language=detected, emotion=emotion.label if emotion else None)

    # 1) Safety first: crisis -> AI assistant voice, no role-play
    if is_crisis(text):
        reply_text = crisis_response(lang)
        reply = _msg(conv, "assistant", reply_text, language=lang, is_ai_generated=True, safety_flag="crisis", provider="safety")
        audio, aerr = (None, None)
        if want_audio:
            audio, aerr = await try_speak(db, user, reply_text, language=lang)  # assistant voice, never the profile
        return _finish(db, conv, user_msg, reply, audio, aerr, None, emotion, AI_LABEL_ASSISTANT,
                       notices + ["Personal Talk paused for your safety. Responding as the AI assistant."])

    # 2) Assistant-only intents (reminders, notes, time, calc, navigation)
    intent = None
    if conv.kind == "assistant":
        intent = detect_intent(text, client_now.replace(tzinfo=None) if client_now else datetime.now())
        if intent.name == "create_note":
            content = intent.data.get("content", text)
            note = MemoryNote(owner_id=user.id, content=content, title=content[:60])
            db.add(note)
            db.flush()
            intent.data["note_id"] = note.id
            canned = ("نوٹ محفوظ ہو گیا۔" if lang == "ur" else "Note save ho gaya." if lang in ("roman_ur", "pa") else "Note saved.")
        else:
            canned = _intent_reply(intent, lang, db, user) if intent.name != "chat" else None
        if canned:
            reply = _msg(conv, "assistant", canned, language=lang, is_ai_generated=True, provider="intent")
            audio, aerr = (await try_speak(db, user, canned, language=lang)) if want_audio else (None, None)
            return _finish(db, conv, user_msg, reply, audio, aerr, intent.to_dict(), emotion, AI_LABEL_ASSISTANT, notices)

    # 3) LLM
    history = db.scalars(
        select(ConversationMessage)
        .where(ConversationMessage.conversation_id == conv.id, ConversationMessage.role.in_(("user", "assistant")),
               ConversationMessage.safety_flag.is_(None))
        .order_by(ConversationMessage.created_at.desc())
        .limit(HISTORY_TURNS)
    ).all()[::-1]
    if profile is not None:
        system = companion_prompt(profile.display_name, profile.relationship_label, lang, profile.speaking_style,
                                  profile.style_examples, profile.personal_info, emotion.label if emotion else None)
        mode = "companion"
    else:
        memory = ""
        if settings.conversation_memory_enabled:
            notes = db.scalars(select(MemoryNote).where(MemoryNote.owner_id == user.id, MemoryNote.profile_id.is_(None))
                               .order_by(MemoryNote.created_at.desc()).limit(5)).all()
            memory = " | ".join(n.content[:200] for n in notes)
        system = assistant_prompt(lang, settings.response_style, emotion.label if emotion else None, memory)
        mode = "assistant"
    msgs = [ChatMessage("system", system)] + [ChatMessage(m.role, m.text) for m in history] + [ChatMessage("user", text)]
    llm = get_llm()
    try:
        res = await llm.generate(msgs, language=lang, emotion=emotion.label if emotion else None, mode=mode)
    except ProviderError as e:
        notices.append(f"Online AI unavailable: {e.message} Showing a basic offline reply.")
        res = await RuleBasedLLM(get_settings()).generate(msgs, language=lang, emotion=emotion.label if emotion else None, mode=mode)
    if res.provider == "rule_based" and get_settings().llm_provider == "rule_based":
        notices.append("Test mode: no online AI model is configured, so replies are basic. See docs/SETUP.md to add a free Groq key.")

    reply = _msg(conv, "assistant", res.text, language=lang, is_ai_generated=True, provider=f"{res.provider}:{res.model}")
    audio, aerr = (None, None)
    if want_audio:
        if profile is not None:
            audio, aerr = await try_speak(db, user, res.text, profile=profile, use_case="personal_talk", language=lang)
        else:
            audio, aerr = await try_speak(db, user, res.text, language=lang)
    return _finish(db, conv, user_msg, reply, audio, aerr, intent.to_dict() if intent else None, emotion, ai_label_for(profile), notices)


def _finish(db, conv, user_msg, reply, audio, aerr, intent, emotion, label, notices) -> TurnOut:
    if audio is not None:
        reply.audio_id = audio.audio_id
    if conv.store_history:
        db.add(user_msg)
        db.add(reply)
        if conv.title in ("New conversation", "") and user_msg.text:
            conv.title = user_msg.text[:60]
    conv.updated_at = now_utc()
    db.commit()
    return TurnOut(
        user_message=MessageOut.model_validate(user_msg),
        reply=MessageOut.model_validate(reply),
        audio=audio,
        audio_error=aerr,
        intent=intent,
        emotion={"label": emotion.label, "confidence": emotion.confidence, "note": "Estimated from your words only; may be wrong."} if emotion else None,
        ai_label=label,
        notices=notices,
    )
