"""Normalized database schema.

Every private resource carries an `owner_id` foreign key and is deleted with its
owner (ON DELETE CASCADE). Voice profiles are linked to consent records; a profile
cannot be processed without an active consent record.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.security.auth import now_utc


def _uuid() -> str:
    return uuid.uuid4().hex


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc, onupdate=now_utc, nullable=False)


# --------------------------------------------------------------------------- users
class User(TimestampMixin, Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(80), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    reset_token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reset_token_expires: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    settings: Mapped[UserSettings] = relationship(back_populates="user", cascade="all, delete-orphan", uselist=False)


class UserSettings(Base):
    __tablename__ = "user_settings"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    preferred_language: Mapped[str] = mapped_column(String(16), default="ur", nullable=False)  # ur | roman_ur | en | pa
    assistant_voice: Mapped[str] = mapped_column(String(16), default="female", nullable=False)  # female | male
    response_style: Mapped[str] = mapped_column(String(32), default="warm", nullable=False)  # warm | concise | detailed
    theme: Mapped[str] = mapped_column(String(16), default="system", nullable=False)
    emotional_analysis_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    save_conversations: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    conversation_memory_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    training_consent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)  # never used unless true
    speech_rate: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc, onupdate=now_utc)

    user: Mapped[User] = relationship(back_populates="settings")


class DeviceSession(Base):
    __tablename__ = "device_sessions"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    refresh_token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    device_name: Mapped[str] = mapped_column(String(120), default="Android device")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)
    last_used_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


# --------------------------------------------------------------------------- voice
class VoiceProfile(TimestampMixin, Base):
    __tablename__ = "voice_profiles"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(16), default="loved_one", nullable=False)  # loved_one | personal | assistant
    display_name: Mapped[str] = mapped_column(String(80), nullable=False)
    relationship_label: Mapped[str] = mapped_column(String(40), default="Other")
    language: Mapped[str] = mapped_column(String(16), default="ur")
    description: Mapped[str] = mapped_column(Text, default="")
    speaking_style: Mapped[str] = mapped_column(Text, default="")
    style_examples: Mapped[str] = mapped_column(Text, default="")  # example phrases / transcripts
    personal_info: Mapped[str] = mapped_column(Text, default="")  # user-supplied facts only
    photo_path: Mapped[str | None] = mapped_column(String(400), nullable=True)
    # draft -> consented -> processing -> preview_ready -> approved | failed | discarded
    status: Mapped[str] = mapped_column(String(20), default="draft", index=True)
    quality_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    quality_notes: Mapped[list] = mapped_column(JSON, default=list)
    provider: Mapped[str | None] = mapped_column(String(40), nullable=True)
    provider_voice_ref: Mapped[str | None] = mapped_column(String(400), nullable=True)
    reference_audio_path: Mapped[str | None] = mapped_column(String(400), nullable=True)  # prepared reference wav
    reference_encrypted: Mapped[bool] = mapped_column(Boolean, default=False)
    reference_text: Mapped[str] = mapped_column(Text, default="")
    voice_settings: Mapped[dict] = mapped_column(JSON, default=dict)  # speed, pitch, volume, similarity
    is_test_profile: Mapped[bool] = mapped_column(Boolean, default=False)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    permissions: Mapped[list[VoiceProfilePermission]] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    samples: Mapped[list[VoiceSample]] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    consents: Mapped[list[ConsentRecord]] = relationship(cascade="all, delete-orphan", passive_deletes=True)


class VoiceProfilePermission(Base):
    __tablename__ = "voice_profile_permissions"
    __table_args__ = (UniqueConstraint("profile_id", "use_case", name="uq_profile_use_case"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    profile_id: Mapped[str] = mapped_column(ForeignKey("voice_profiles.id", ondelete="CASCADE"), index=True, nullable=False)
    use_case: Mapped[str] = mapped_column(String(32), nullable=False)
    allowed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    previewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc, onupdate=now_utc)


class ConsentRecord(Base):
    __tablename__ = "consent_records"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    profile_id: Mapped[str] = mapped_column(ForeignKey("voice_profiles.id", ondelete="CASCADE"), index=True, nullable=False)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    speaker_status: Mapped[str] = mapped_column(String(16), nullable=False)  # self | living_other | deceased | synthetic_test
    owns_or_permitted: Mapped[bool] = mapped_column(Boolean, default=False)
    speaker_consented: Mapped[bool] = mapped_column(Boolean, default=False)
    legal_family_authorization: Mapped[bool] = mapped_column(Boolean, default=False)
    no_misuse_pledge: Mapped[bool] = mapped_column(Boolean, default=False)
    consenting_person_name: Mapped[str] = mapped_column(String(120), default="")
    authorizer_relationship: Mapped[str] = mapped_column(String(80), default="")
    evidence_note: Mapped[str] = mapped_column(Text, default="")
    consent_statement_sample_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    verification_level: Mapped[str] = mapped_column(String(16), default="self_declared")  # self_declared | recorded_statement
    terms_version: Mapped[str] = mapped_column(String(16), default="1.0")
    ip_address: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class VoiceSample(Base):
    __tablename__ = "voice_samples"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    profile_id: Mapped[str] = mapped_column(ForeignKey("voice_profiles.id", ondelete="CASCADE"), index=True, nullable=False)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    file_path: Mapped[str] = mapped_column(String(400), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), default="")
    mime_type: Mapped[str] = mapped_column(String(64), default="audio/wav")
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    duration_s: Mapped[float] = mapped_column(Float, default=0)
    sample_rate: Mapped[int] = mapped_column(Integer, default=0)
    speech_ratio: Mapped[float] = mapped_column(Float, default=0)
    rms_db: Mapped[float] = mapped_column(Float, default=-99)
    clipping_ratio: Mapped[float] = mapped_column(Float, default=0)
    quality_score: Mapped[float] = mapped_column(Float, default=0)
    quality_issues: Mapped[list] = mapped_column(JSON, default=list)
    transcript: Mapped[str] = mapped_column(Text, default="")
    is_consent_statement: Mapped[bool] = mapped_column(Boolean, default=False)
    encrypted: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)


class VoiceProcessingJob(Base):
    __tablename__ = "voice_processing_jobs"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    profile_id: Mapped[str] = mapped_column(ForeignKey("voice_profiles.id", ondelete="CASCADE"), index=True, nullable=False)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="queued")  # queued | running | succeeded | failed
    stage: Mapped[str] = mapped_column(String(40), default="queued")
    progress: Mapped[int] = mapped_column(Integer, default=0)
    message: Mapped[str] = mapped_column(Text, default="")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class GeneratedAudio(Base):
    __tablename__ = "generated_audio"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    profile_id: Mapped[str | None] = mapped_column(ForeignKey("voice_profiles.id", ondelete="CASCADE"), nullable=True, index=True)
    file_path: Mapped[str] = mapped_column(String(400), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), default="audio/mpeg")
    text: Mapped[str] = mapped_column(Text, default="")
    provider: Mapped[str] = mapped_column(String(40), default="")
    voice_label: Mapped[str] = mapped_column(String(120), default="")
    purpose: Mapped[str] = mapped_column(String(32), default="assistant")
    is_ai_generated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    encrypted: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc, index=True)


# --------------------------------------------------------------------------- memories
class OriginalRecording(TimestampMixin, Base):
    __tablename__ = "original_recordings"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    profile_id: Mapped[str | None] = mapped_column(ForeignKey("voice_profiles.id", ondelete="SET NULL"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    recorded_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    file_path: Mapped[str] = mapped_column(String(400), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), default="audio/mp4")
    original_filename: Mapped[str] = mapped_column(String(255), default="")
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    duration_s: Mapped[float] = mapped_column(Float, default=0)
    encrypted: Mapped[bool] = mapped_column(Boolean, default=False)


class MemoryNote(TimestampMixin, Base):
    __tablename__ = "memory_notes"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    profile_id: Mapped[str | None] = mapped_column(ForeignKey("voice_profiles.id", ondelete="CASCADE"), nullable=True, index=True)
    recording_id: Mapped[str | None] = mapped_column(ForeignKey("original_recordings.id", ondelete="CASCADE"), nullable=True)
    title: Mapped[str] = mapped_column(String(160), default="")
    content: Mapped[str] = mapped_column(Text, nullable=False)


# --------------------------------------------------------------------------- conversations
class Conversation(Base):
    __tablename__ = "conversations"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(16), default="assistant")  # assistant | personal_talk
    title: Mapped[str] = mapped_column(String(160), default="New conversation")
    language: Mapped[str] = mapped_column(String(16), default="ur")
    store_history: Mapped[bool] = mapped_column(Boolean, default=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc, onupdate=now_utc)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    messages: Mapped[list[ConversationMessage]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="ConversationMessage.created_at"
    )
    profile_links: Mapped[list[ConversationProfile]] = relationship(cascade="all, delete-orphan", passive_deletes=True)


class ConversationProfile(Base):
    __tablename__ = "conversation_profiles"
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), primary_key=True)
    profile_id: Mapped[str] = mapped_column(ForeignKey("voice_profiles.id", ondelete="CASCADE"), primary_key=True, index=True)


class ConversationMessage(Base):
    __tablename__ = "conversation_messages"
    __table_args__ = (Index("ix_msg_conv_created", "conversation_id", "created_at"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)  # user | assistant | notice
    text: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(16), default="")
    emotion: Mapped[str | None] = mapped_column(String(24), nullable=True)
    safety_flag: Mapped[str | None] = mapped_column(String(24), nullable=True)
    is_ai_generated: Mapped[bool] = mapped_column(Boolean, default=False)
    audio_id: Mapped[str | None] = mapped_column(ForeignKey("generated_audio.id", ondelete="SET NULL"), nullable=True)
    provider: Mapped[str] = mapped_column(String(40), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)


# --------------------------------------------------------------------------- reminders
class Reminder(TimestampMixin, Base):
    __tablename__ = "reminders"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    client_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="")
    due_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)  # local wall-clock time
    recurrence: Mapped[str] = mapped_column(String(16), default="none")  # none | daily | weekly | monthly
    completed: Mapped[bool] = mapped_column(Boolean, default=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    voice_profile_id: Mapped[str | None] = mapped_column(ForeignKey("voice_profiles.id", ondelete="SET NULL"), nullable=True)


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    reminder_id: Mapped[str | None] = mapped_column(ForeignKey("reminders.id", ondelete="CASCADE"), nullable=True)
    title: Mapped[str] = mapped_column(String(200), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    scheduled_for: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc)


# --------------------------------------------------------------------------- audit
class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    # SET NULL keeps a minimal trail of account deletion without personal data.
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(40), default="")
    resource_id: Mapped[str] = mapped_column(String(64), default="")
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    ip_address: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_utc, index=True)
