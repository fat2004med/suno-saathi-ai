"""Ownership-checked access to voice profiles, consent rules and permissions."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError, bad_request, forbidden, not_found
from app.models import DEFAULT_PERMISSIONS, USE_CASES, ConsentRecord, User, VoiceProfile, VoiceProfilePermission, VoiceSample
from app.schemas.models import ConsentIn, PermissionOut, VoiceProfileOut

LOCKED_USE_CASES = {"public_sharing"}  # not offered in this version; always off


def get_owned_profile(db: Session, user: User, profile_id: str) -> VoiceProfile:
    p = db.get(VoiceProfile, profile_id)
    if p is None or p.owner_id != user.id or p.status == "deleted":
        # same response for "missing" and "someone else's" (no enumeration)
        raise not_found("Voice profile")
    return p


def ensure_permissions(db: Session, profile: VoiceProfile) -> dict[str, VoiceProfilePermission]:
    existing = {p.use_case: p for p in profile.permissions}
    for uc in USE_CASES:
        if uc not in existing:
            perm = VoiceProfilePermission(profile_id=profile.id, use_case=uc, allowed=DEFAULT_PERMISSIONS[uc])
            db.add(perm)
            profile.permissions.append(perm)
            existing[uc] = perm
    return existing


def active_consent(profile: VoiceProfile) -> ConsentRecord | None:
    live = [c for c in profile.consents if c.revoked_at is None]
    return max(live, key=lambda c: c.created_at) if live else None


def consent_status(profile: VoiceProfile) -> str:
    c = active_consent(profile)
    if c is None:
        return "revoked" if profile.consents else "missing"
    return "verified" if c.verification_level == "recorded_statement" else "self_declared"


def validate_consent(db: Session, profile: VoiceProfile, data: ConsentIn) -> str:
    """Return verification level or raise a friendly 400."""
    if not data.owns_or_permitted:
        raise bad_request("You must own this recording or have permission to use it.", "consent_required")
    if not data.no_misuse_pledge:
        raise bad_request("You must agree not to use the voice for impersonation, fraud, harassment or deception.", "consent_required")
    if data.speaker_status == "self":
        return "self_declared"
    if data.speaker_status == "synthetic_test":
        if not profile.is_test_profile:
            raise bad_request("Synthetic test consent is only for test profiles.", "consent_invalid")
        return "self_declared"
    if data.speaker_status == "living_other":
        if not data.speaker_consented:
            raise bad_request("The speaker must explicitly consent to voice cloning.", "consent_required")
        if not data.consenting_person_name.strip():
            raise bad_request("Please enter the name of the person who gave consent.", "consent_required")
        # Stronger verification: a recorded consent statement spoken by that person.
        sid = data.consent_statement_sample_id
        sample = db.get(VoiceSample, sid) if sid else None
        if sample is None or sample.profile_id != profile.id or not sample.is_consent_statement:
            raise bad_request(
                "For another living person's voice, record or upload a short consent statement spoken by them "
                "(for example: 'Main [naam], Suno Saathi AI mein apni awaaz ki AI copy banane ki ijazat deta/deti hoon.').",
                "consent_statement_required",
            )
        return "recorded_statement"
    if data.speaker_status == "deceased":
        if not data.legal_family_authorization:
            raise bad_request("Please confirm you have appropriate legal and family authorization.", "consent_required")
        if not data.consenting_person_name.strip() or not data.authorizer_relationship.strip():
            raise bad_request("Please enter the authorizing person's name and their relationship.", "consent_required")
        return "self_declared"
    raise bad_request("Unknown speaker status.")


def require_use_allowed(profile: VoiceProfile, use_case: str, allow_unapproved: bool = False) -> None:
    if active_consent(profile) is None:
        raise forbidden("Consent for this voice profile is missing or has been revoked.")
    if not allow_unapproved and profile.status != "approved":
        raise AppError(409, "profile_not_approved", "This voice profile has not been approved yet. Preview and approve it in Voice Studio.")
    if use_case in ("assistant",):
        return
    perm = next((p for p in profile.permissions if p.use_case == use_case), None)
    allowed = perm.allowed if perm else DEFAULT_PERMISSIONS.get(use_case, False)
    if not allowed:
        raise forbidden(f"Using this voice for '{use_case.replace('_', ' ')}' is not allowed. Change it in Profile Permissions.")


def profile_out(db: Session, p: VoiceProfile) -> VoiceProfileOut:
    ensure_permissions(db, p)
    count = db.scalar(
        select(func.count()).select_from(VoiceSample).where(VoiceSample.profile_id == p.id, VoiceSample.is_consent_statement.is_(False))
    )
    out = VoiceProfileOut.model_validate(p)
    out.has_photo = bool(p.photo_path)
    out.consent_status = consent_status(p)
    out.sample_count = int(count or 0)
    out.permissions = [PermissionOut.model_validate(x) for x in sorted(p.permissions, key=lambda x: USE_CASES.index(x.use_case))]
    return out
