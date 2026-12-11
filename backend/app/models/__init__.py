from app.models.entities import (  # noqa: F401
    AuditLog,
    ConsentRecord,
    Conversation,
    ConversationMessage,
    ConversationProfile,
    DeviceSession,
    GeneratedAudio,
    MemoryNote,
    Notification,
    OriginalRecording,
    Reminder,
    User,
    UserSettings,
    VoiceProcessingJob,
    VoiceProfile,
    VoiceProfilePermission,
    VoiceSample,
)

USE_CASES = (
    "personal_talk",
    "read_reminders",
    "read_explanations",
    "read_notes",
    "public_sharing",
    "export_voice_model",
)
# Personal Talk is allowed by default once a profile is approved; everything else
# requires an explicit opt-in (and a preview) by the owner.
DEFAULT_PERMISSIONS = {uc: (uc == "personal_talk") for uc in USE_CASES}
