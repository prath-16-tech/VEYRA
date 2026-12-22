"""Focused unit tests for Person 04 Emergency HealthPass service logic."""

from datetime import datetime, timedelta, timezone

import pytest

from app.emergency import (
    EmergencyHealthPassService,
    EmergencyTokenExpiredError,
    EmergencyTokenNotFoundError,
    EmergencyTokenRevokedError,
    InMemoryEmergencyAccessLogger,
    InMemoryEmergencyTokenRepository,
    hash_emergency_token,
)
from app.schemas.emergency import (
    EmergencyAccessOutcome,
    EmergencyAllergyItem,
    EmergencyContact,
    EmergencyField,
    EmergencyMedicationItem,
    EmergencyProfileInput,
    EmergencyTokenCreateRequest,
    EmergencyTokenStatus,
)


class _ManualClock:
    def __init__(self, start: datetime) -> None:
        self.current = start

    def __call__(self) -> datetime:
        return self.current

    def advance(self, **kwargs) -> None:
        self.current = self.current + timedelta(**kwargs)


def _sample_profile() -> EmergencyProfileInput:
    return EmergencyProfileInput(
        healthpass_id="VEYRA-DEMO-0001",
        full_name="Aarav Kulkarni",
        date_of_birth="1996-04-12",
        blood_group="O+",
        allergies=[
            EmergencyAllergyItem(substance="Penicillin", severity="HIGH", verification_status="verified"),
            EmergencyAllergyItem(substance="Unconfirmed dust sensitivity", verification_status="uncertain"),
        ],
        medical_conditions=["Mild Asthma"],
        emergency_contact=EmergencyContact(
            name="Meera Kulkarni",
            relation="Sister",
            phone="+91-90000-00001",
        ),
        active_medications=[
            EmergencyMedicationItem(
                medicine_name="Budesonide + Formoterol",
                strength="200 mcg / 6 mcg",
                frequency="Twice daily",
                verification_status="verified",
            ),
            EmergencyMedicationItem(
                medicine_name="Pending OCR Drug",
                strength="500 mg",
                verification_status="pending",
            ),
        ],
    )


def test_qr_payload_contains_only_token_or_url_never_patient_data():
    repo = InMemoryEmergencyTokenRepository()
    logger = InMemoryEmergencyAccessLogger()
    clock = _ManualClock(datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc))
    profile = _sample_profile()

    service_token_only = EmergencyHealthPassService(repo, logger, qr_base_url="", clock=clock)
    issued = service_token_only.create_token(
        EmergencyTokenCreateRequest(
            patient_id="patient-secret-uuid-123",
            approved_fields=[EmergencyField.BLOOD_GROUP, EmergencyField.ALLERGIES],
            ttl_minutes=30,
        )
    )

    assert issued.qr_payload == issued.access_token
    assert issued.qr_payload_format == "opaque_token"
    assert len(issued.access_token) >= 32
    # Must NEVER contain any patient identifier or PHI
    for forbidden in (
        "patient-secret-uuid-123",
        profile.full_name,
        profile.healthpass_id,
        profile.blood_group,
        profile.date_of_birth,
        "Penicillin",
        profile.emergency_contact.phone,
    ):
        assert forbidden not in issued.qr_payload

    # Repository must store ONLY SHA-256 hash, never raw bearer token
    stored = repo.get_by_id(issued.token_id)
    assert stored is not None
    assert stored.token_hash == hash_emergency_token(issued.access_token)
    assert stored.token_hash != issued.access_token

    # URL-mode QR payload contains only configured base URL + opaque token
    service_url = EmergencyHealthPassService(
        repo,
        logger,
        qr_base_url="https://veyra.example/api/v1/emergency",
        clock=clock,
    )
    issued_url = service_url.create_token(
        EmergencyTokenCreateRequest(
            patient_id="patient-secret-uuid-123",
            approved_fields=[EmergencyField.BLOOD_GROUP],
        )
    )
    assert issued_url.qr_payload_format == "token_url"
    assert issued_url.qr_payload == f"https://veyra.example/api/v1/emergency/{issued_url.access_token}"
    assert "patient-secret-uuid-123" not in issued_url.qr_payload


def test_approved_field_filtering_and_unverified_exclusion():
    repo = InMemoryEmergencyTokenRepository()
    logger = InMemoryEmergencyAccessLogger()
    clock = _ManualClock(datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc))
    service = EmergencyHealthPassService(repo, logger, clock=clock)
    profile = _sample_profile()

    issued = service.create_token(
        EmergencyTokenCreateRequest(
            patient_id="pat_01",
            approved_fields=[
                EmergencyField.BLOOD_GROUP,
                EmergencyField.ALLERGIES,
                EmergencyField.ACTIVE_MEDICATIONS,
            ],
            ttl_minutes=60,
        )
    )

    view = service.resolve_emergency_profile(
        raw_token=issued.access_token,
        profile_loader=lambda _pid: profile,
        accessor_context="ambulance-kiosk-demo",
    )

    assert set(view.data.keys()) == {"blood_group", "allergies", "active_medications"}
    # Unapproved fields must NOT be leaked
    assert "full_name" not in view.data
    assert "date_of_birth" not in view.data
    assert "emergency_contact" not in view.data
    assert "medical_conditions" not in view.data
    assert "healthpass_id" not in view.data

    # Unverified allergy and pending OCR medication must be excluded
    assert view.excluded_unverified_allergies_count == 1
    assert view.excluded_unverified_medications_count == 1
    assert [a["substance"] for a in view.data["allergies"]] == ["Penicillin"]
    assert [m["medicine_name"] for m in view.data["active_medications"]] == ["Budesonide + Formoterol"]

    # Access logger records GRANTED without PHI
    assert len(logger.events) == 1
    event = logger.events[0]
    assert event.outcome == EmergencyAccessOutcome.GRANTED
    assert event.patient_id == "pat_01"
    assert event.token_id == issued.token_id
    assert event.accessor_context == "ambulance-kiosk-demo"
    assert "Penicillin" not in str(event.model_dump())
    assert issued.access_token not in str(event.model_dump())


def test_expiry_blocks_access_and_logs_outcome():
    repo = InMemoryEmergencyTokenRepository()
    logger = InMemoryEmergencyAccessLogger()
    clock = _ManualClock(datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc))
    service = EmergencyHealthPassService(repo, logger, clock=clock)

    issued = service.create_token(
        EmergencyTokenCreateRequest(patient_id="pat_exp", ttl_minutes=15)
    )

    clock.advance(minutes=16)

    with pytest.raises(EmergencyTokenExpiredError):
        service.resolve_emergency_profile(
            raw_token=issued.access_token,
            profile_loader=lambda _pid: _sample_profile(),
        )

    assert logger.events[-1].outcome == EmergencyAccessOutcome.EXPIRED
    summaries = service.list_patient_tokens("pat_exp")
    assert summaries[0].status == EmergencyTokenStatus.EXPIRED


def test_revocation_blocks_access_and_enforces_patient_ownership():
    repo = InMemoryEmergencyTokenRepository()
    logger = InMemoryEmergencyAccessLogger()
    clock = _ManualClock(datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc))
    service = EmergencyHealthPassService(repo, logger, clock=clock)

    issued = service.create_token(
        EmergencyTokenCreateRequest(patient_id="pat_owner", ttl_minutes=60)
    )

    # Another patient cannot revoke this token
    with pytest.raises(EmergencyTokenNotFoundError):
        service.revoke_token(token_id=issued.token_id, patient_id="pat_other")

    revoked = service.revoke_token(token_id=issued.token_id, patient_id="pat_owner")
    assert revoked.status == EmergencyTokenStatus.REVOKED
    assert revoked.revoked_at == clock.current

    with pytest.raises(EmergencyTokenRevokedError):
        service.resolve_emergency_profile(
            raw_token=issued.access_token,
            profile_loader=lambda _pid: _sample_profile(),
        )

    assert logger.events[-1].outcome == EmergencyAccessOutcome.REVOKED


def test_fail_closed_verification_status_filtering():
    """Omitted, None, pending, uncertain, unknown, and rejected statuses must ALL be excluded."""
    repo = InMemoryEmergencyTokenRepository()
    logger = InMemoryEmergencyAccessLogger()
    clock = _ManualClock(datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc))
    service = EmergencyHealthPassService(repo, logger, clock=clock)

    profile = EmergencyProfileInput(
        blood_group="A+",
        allergies=[
            EmergencyAllergyItem(substance="Verified Penicillin", verification_status="verified"),
            EmergencyAllergyItem(substance="Confirmed Sulfa", verification_status="CONFIRMED"),
            EmergencyAllergyItem(substance="Omitted Status Allergy"),  # defaults to "pending"
            EmergencyAllergyItem(substance="Explicit None Allergy", verification_status=None),
            EmergencyAllergyItem(substance="Blank Status Allergy", verification_status="   "),
            EmergencyAllergyItem(substance="Pending Allergy", verification_status="pending"),
            EmergencyAllergyItem(substance="Rejected Allergy", verification_status="rejected"),
            EmergencyAllergyItem(substance="Unknown Allergy", verification_status="unknown"),
        ],
        active_medications=[
            EmergencyMedicationItem(medicine_name="Verified Metformin", verification_status="verified"),
            EmergencyMedicationItem(medicine_name="Confirmed Amlodipine", verification_status="confirmed"),
            EmergencyMedicationItem(medicine_name="Omitted Status Drug"),  # defaults to "pending"
            EmergencyMedicationItem(medicine_name="Explicit None Drug", verification_status=None),
            EmergencyMedicationItem(medicine_name="Pending OCR Drug", verification_status="pending"),
            EmergencyMedicationItem(medicine_name="Rejected OCR Drug", verification_status="rejected"),
            EmergencyMedicationItem(medicine_name="Uncertain Drug", verification_status="uncertain"),
        ],
    )

    assert EmergencyAllergyItem(substance="Test").verification_status == "pending"
    assert EmergencyMedicationItem(medicine_name="Test").verification_status == "pending"

    issued = service.create_token(
        EmergencyTokenCreateRequest(
            patient_id="pat_fail_closed",
            approved_fields=[EmergencyField.ALLERGIES, EmergencyField.ACTIVE_MEDICATIONS],
        )
    )
    view = service.resolve_emergency_profile(
        raw_token=issued.access_token,
        profile_loader=lambda _pid: profile,
    )

    assert [a["substance"] for a in view.data["allergies"]] == [
        "Verified Penicillin",
        "Confirmed Sulfa",
    ]
    assert view.excluded_unverified_allergies_count == 6
    assert [m["medicine_name"] for m in view.data["active_medications"]] == [
        "Verified Metformin",
        "Confirmed Amlodipine",
    ]
    assert view.excluded_unverified_medications_count == 5


def test_unknown_token_and_invalid_config_rejected():
    repo = InMemoryEmergencyTokenRepository()
    logger = InMemoryEmergencyAccessLogger()
    service = EmergencyHealthPassService(repo, logger, max_ttl_minutes=120)

    with pytest.raises(EmergencyTokenNotFoundError):
        service.resolve_emergency_profile(
            raw_token="totally-invalid-token",
            profile_loader=lambda _pid: _sample_profile(),
        )
    assert logger.events[-1].outcome == EmergencyAccessOutcome.NOT_FOUND

    with pytest.raises(ValueError):
        service.create_token(EmergencyTokenCreateRequest(patient_id="pat_01", ttl_minutes=999))

    bad_url_service = EmergencyHealthPassService(repo, logger, qr_base_url="ftp://invalid-host")
    with pytest.raises(ValueError):
        bad_url_service.create_token(EmergencyTokenCreateRequest(patient_id="pat_01"))
