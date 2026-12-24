"""Small PostgreSQL helpers for the real browser acceptance flow.

Only synthetic browser-acceptance doctors may be promoted for the test. The
verification helper never changes an existing non-test account. The persistence
helper is read-only.
"""
from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.database import SessionLocal
from app.models.consultation import Consultation, DoctorPrescription
from app.models.doctor import DoctorProfile
from app.models.patient import PatientProfile
from app.models.user import User


def require_synthetic_identity(email: str, expected_prefix: str) -> User:
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        if user is None or not user.full_name.startswith(expected_prefix):
            raise RuntimeError("Synthetic acceptance account was not found; no database rows were changed.")
        return user


def verify_doctor(email: str) -> None:
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        if (
            user is None
            or user.role.value != "doctor"
            or not user.email.endswith("@veyra.test.com")
            or not user.full_name.startswith("Dr Synthetic Browser Doctor ")
        ):
            raise RuntimeError("Refusing to verify an account outside the synthetic browser test scope.")
        doctor = db.scalar(select(DoctorProfile).where(DoctorProfile.user_id == user.id))
        if doctor is None:
            raise RuntimeError("Synthetic doctor profile is missing.")
        doctor.is_verified = True
        db.commit()
    print("PASS: isolated synthetic browser doctor is verified in PostgreSQL")


def verify_clinical_rows(patient_email: str, doctor_email: str, complaint: str, medicine: str) -> None:
    with SessionLocal() as db:
        patient_user = db.scalar(select(User).where(User.email == patient_email))
        doctor_user = db.scalar(select(User).where(User.email == doctor_email))
        if (
            patient_user is None
            or doctor_user is None
            or not patient_user.full_name.startswith("Synthetic Browser Patient")
            or not doctor_user.full_name.startswith("Dr Synthetic Browser Doctor ")
        ):
            raise RuntimeError("Acceptance identities are not the expected synthetic accounts.")
        patient = db.scalar(select(PatientProfile).where(PatientProfile.user_id == patient_user.id))
        doctor = db.scalar(select(DoctorProfile).where(DoctorProfile.user_id == doctor_user.id))
        if patient is None or doctor is None:
            raise RuntimeError("Acceptance patient or doctor profile is missing.")
        consultation = db.scalar(
            select(Consultation).where(
                Consultation.patient_id == patient.id,
                Consultation.doctor_id == doctor.id,
                Consultation.chief_complaint == complaint,
            )
        )
        prescription = db.scalar(
            select(DoctorPrescription).where(
                DoctorPrescription.patient_id == patient.id,
                DoctorPrescription.doctor_id == doctor.id,
                DoctorPrescription.medicine == medicine,
            )
        )
        if consultation is None or prescription is None:
            raise RuntimeError("Consultation and prescription were not both persisted in PostgreSQL.")
    print("PASS: browser-created consultation and prescription are persisted in PostgreSQL")


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "verify-doctor" and len(sys.argv) == 3:
        verify_doctor(sys.argv[2])
    elif mode == "verify-clinical" and len(sys.argv) == 6:
        verify_clinical_rows(*sys.argv[2:])
    else:
        raise SystemExit("usage: browser_acceptance_db.py verify-doctor EMAIL | verify-clinical PATIENT_EMAIL DOCTOR_EMAIL COMPLAINT MEDICINE")
