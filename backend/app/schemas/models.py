"""Pydantic request/response schemas (validation for every API request)."""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

Lang = Literal["ur", "roman_ur", "en", "pa"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ------------------------------------------------------------------ auth
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=80)
    preferred_language: Lang = "ur"
    device_name: str = Field(default="Android device", max_length=120)

    @field_validator("password")
    @classmethod
    def strong(cls, v: str) -> str:
        if not any(c.isdigit() for c in v) or not any(c.isalpha() for c in v):
            raise ValueError("Password must contain letters and at least one number.")
        return v


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    device_name: str = Field(default="Android device", max_length=120)


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=10, max_length=200)


class PasswordResetRequestIn(BaseModel):
    email: EmailStr


class PasswordResetConfirmIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    new_password: str = Field(min_length=8, max_length=128)


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class UserOut(ORM):
    id: str
    email: str
    display_name: str
    created_at: datetime


class UserUpdateIn(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=80)


class SettingsOut(ORM):
    preferred_language: str
    assistant_voice: str
    response_style: str
    theme: str
    emotional_analysis_enabled: bool
    save_conversations: bool
    conversation_memory_enabled: bool
    training_consent: bool
    speech_rate: float


class SettingsIn(BaseModel):
    preferred_language: Lang | None = None
    assistant_voice: Literal["female", "male"] | None = None
    response_style: Literal["warm", "concise", "detailed"] | None = None
    theme: Literal["system", "light", "dark"] | None = None
    emotional_analysis_enabled: bool | None = None
    save_conversations: bool | None = None
    conversation_memory_enabled: bool | None = None
    training_consent: bool | None = None
    speech_rate: float | None = Field(default=None, ge=0.5, le=2.0)


class SessionOut(ORM):
    id: str
    device_name: str
    created_at: datetime
    last_used_at: datetime
    current: bool = False


# ------------------------------------------------------------------ voice profiles
Relationship = str


class VoiceSettings(BaseModel):
    speed: float = Field(default=1.0, ge=0.5, le=2.0)
    pitch: int = Field(default=0, ge=-6, le=6)
    volume: float = Field(default=1.0, ge=0.1, le=1.5)
    similarity: float = Field(default=0.8, ge=0.0, le=1.0)
    gender: Literal["female", "male"] = "female"  # used by test mode / fallback voices
    pronunciation_notes: str = Field(default="", max_length=500)


class VoiceProfileIn(BaseModel):
    display_name: str = Field(min_length=1, max_length=80)
    kind: Literal["loved_one", "personal", "assistant"] = "loved_one"
    relationship_label: str = Field(default="Other", max_length=40)
    language: Lang = "ur"
    description: str = Field(default="", max_length=2000)
    speaking_style: str = Field(default="", max_length=2000)
    style_examples: str = Field(default="", max_length=4000)
    personal_info: str = Field(default="", max_length=6000)
    voice_settings: VoiceSettings = VoiceSettings()


class VoiceProfileUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=80)
    relationship_label: str | None = Field(default=None, max_length=40)
    language: Lang | None = None
    description: str | None = Field(default=None, max_length=2000)
    speaking_style: str | None = Field(default=None, max_length=2000)
    style_examples: str | None = Field(default=None, max_length=4000)
    personal_info: str | None = Field(default=None, max_length=6000)
    voice_settings: VoiceSettings | None = None
    status: Literal["approved", "discarded"] | None = None


class ConsentIn(BaseModel):
    speaker_status: Literal["self", "living_other", "deceased", "synthetic_test"]
    owns_or_permitted: bool
    speaker_consented: bool = False
    legal_family_authorization: bool = False
    no_misuse_pledge: bool
    consenting_person_name: str = Field(default="", max_length=120)
    authorizer_relationship: str = Field(default="", max_length=80)
    evidence_note: str = Field(default="", max_length=2000)
    consent_statement_sample_id: str | None = None


class ConsentOut(ORM):
    id: str
    speaker_status: str
    owns_or_permitted: bool
    speaker_consented: bool
    legal_family_authorization: bool
    no_misuse_pledge: bool
    consenting_person_name: str
    authorizer_relationship: str
    verification_level: str
    terms_version: str
    created_at: datetime
    revoked_at: datetime | None


class VoiceSampleOut(ORM):
    id: str
    profile_id: str
    original_filename: str
    mime_type: str
    size_bytes: int
    duration_s: float
    sample_rate: int
    speech_ratio: float
    rms_db: float
    clipping_ratio: float
    quality_score: float
    quality_issues: list
    transcript: str
    is_consent_statement: bool
    created_at: datetime


class PermissionOut(ORM):
    use_case: str
    allowed: bool
    previewed_at: datetime | None


class VoiceProfileOut(ORM):
    id: str
    kind: str
    display_name: str
    relationship_label: str
    language: str
    description: str
    speaking_style: str
    style_examples: str
    personal_info: str
    has_photo: bool = False
    status: str
    quality_score: float | None
    quality_notes: list
    provider: str | None
    voice_settings: dict
    is_test_profile: bool
    created_at: datetime
    updated_at: datetime
    last_used_at: datetime | None
    consent_status: str = "missing"
    sample_count: int = 0
    permissions: list[PermissionOut] = []


class PermissionsPatch(BaseModel):
    permissions: dict[str, bool]


class JobOut(ORM):
    id: str
    profile_id: str
    status: str
    stage: str
    progress: int
    message: str
    error: str | None
    created_at: datetime
    finished_at: datetime | None


class PreviewIn(BaseModel):
    text: str | None = Field(default=None, max_length=400)
    use_case: str | None = None


class AudioOut(BaseModel):
    audio_id: str
    url: str
    mime_type: str
    voice_label: str
    provider: str
    is_ai_generated: bool = True
    is_clone: bool = False
    label: str


# ------------------------------------------------------------------ conversations
class ConversationIn(BaseModel):
    kind: Literal["assistant", "personal_talk"] = "assistant"
    profile_id: str | None = None
    title: str | None = Field(default=None, max_length=160)
    language: Lang | None = None


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    want_audio: bool = True
    client_now: datetime | None = None  # phone's local time, for reminders


class MessageOut(ORM):
    id: str
    role: str
    text: str
    language: str
    emotion: str | None
    safety_flag: str | None
    is_ai_generated: bool
    provider: str
    created_at: datetime
    audio_id: str | None = None


class ConversationOut(ORM):
    id: str
    kind: str
    title: str
    language: str
    store_history: bool
    started_at: datetime
    updated_at: datetime
    ended_at: datetime | None
    profile_id: str | None = None
    profile_name: str | None = None
    last_message: str | None = None


class ConversationDetail(ConversationOut):
    messages: list[MessageOut] = []


class TurnOut(BaseModel):
    user_message: MessageOut
    reply: MessageOut
    audio: AudioOut | None = None
    audio_error: str | None = None
    intent: dict | None = None
    emotion: dict | None = None
    ai_label: str
    notices: list[str] = []
    transcript: str | None = None


# ------------------------------------------------------------------ memories / notes
class RecordingOut(ORM):
    id: str
    profile_id: str | None
    title: str
    description: str
    recorded_on: date | None
    mime_type: str
    original_filename: str
    size_bytes: int
    duration_s: float
    created_at: datetime
    kind: str = "original_recording"
    notes: list[NoteOut] = []


class RecordingUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=4000)
    recorded_on: date | None = None
    profile_id: str | None = None


class NoteIn(BaseModel):
    content: str = Field(min_length=1, max_length=8000)
    title: str = Field(default="", max_length=160)
    profile_id: str | None = None
    recording_id: str | None = None


class NoteOut(ORM):
    id: str
    title: str
    content: str
    profile_id: str | None
    recording_id: str | None
    created_at: datetime
    updated_at: datetime


# ------------------------------------------------------------------ reminders
class ReminderIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    notes: str = Field(default="", max_length=2000)
    due_at: datetime
    recurrence: Literal["none", "daily", "weekly", "monthly"] = "none"
    voice_profile_id: str | None = None
    client_id: str | None = Field(default=None, max_length=64)


class ReminderPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    notes: str | None = Field(default=None, max_length=2000)
    due_at: datetime | None = None
    recurrence: Literal["none", "daily", "weekly", "monthly"] | None = None
    completed: bool | None = None
    voice_profile_id: str | None = None


class ReminderOut(ORM):
    id: str
    client_id: str | None
    title: str
    notes: str
    due_at: datetime
    recurrence: str
    completed: bool
    completed_at: datetime | None
    voice_profile_id: str | None
    created_at: datetime
    updated_at: datetime


class SpeakIn(BaseModel):
    text: str = Field(min_length=1, max_length=1500)
    profile_id: str | None = None
    use_case: Literal["assistant", "read_reminders", "read_explanations", "read_notes", "personal_talk"] = "assistant"
    language: Lang | None = None


TokenOut.model_rebuild()
RecordingOut.model_rebuild()
