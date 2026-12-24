"""Opt-in live acceptance against local PostgreSQL, backend, OCR and MI services.

Uses fresh synthetic identities and an explicitly synthetic OCR sample. Existing rows
are not changed or deleted. Run from backend with its venv:
    python scripts/live_postgres_acceptance.py
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
from uuid import uuid4

import httpx
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.database import SessionLocal
from app.models.doctor import DoctorProfile
from app.models.medical_record import MedicalRecord
from app.models.user import User

BASE = "http://127.0.0.1:8000/api/v1"
SAMPLE = Path(__file__).resolve().parents[2] / "ocr-engine" / "sample_documents" / "rx_clear.png"
PASSWORD = "SyntheticAcceptancePass2026!"


def check(response: httpx.Response, expected: int, label: str):
    if response.status_code != expected:
        raise AssertionError(f"{label}: expected HTTP {expected}, got {response.status_code}: {response.text[:400]}")
    return response.json() if response.content else None


def register(client: httpx.Client, role: str, email: str):
    if role == "patient":
        response = client.post(f"{BASE}/auth/register/patient", json={"email": email, "password": PASSWORD, "full_name": "Synthetic Acceptance Patient", "phone": "+910000000001"})
    else:
        response = client.post(f"{BASE}/auth/register/doctor", json={"email": email, "password": PASSWORD, "full_name": "Dr Synthetic Acceptance", "specialization": "General Medicine", "registration_number": f"SYN-{uuid4().hex[:12]}", "hospital_affiliation": "Synthetic Test Clinic"})
    check(response, 201, f"register {role}")
    tokens = check(client.post(f"{BASE}/auth/login", json={"email": email, "password": PASSWORD}), 200, f"login {role}")
    return {"Authorization": f"Bearer {tokens['access_token']}"}


def main():
    if not SAMPLE.is_file():
        raise RuntimeError(f"Synthetic OCR document is missing: {SAMPLE}")
    suffix = uuid4().hex[:12]
    with httpx.Client(timeout=180) as client:
        patient_headers = register(client, "patient", f"live-patient-{suffix}@veyra.test.com")
        doctor_headers = register(client, "doctor", f"live-doctor-{suffix}@veyra.test.com")
        patient = check(client.get(f"{BASE}/patients/me", headers=patient_headers), 200, "patient profile")
        doctor = check(client.get(f"{BASE}/doctors/me", headers=doctor_headers), 200, "doctor profile")

        # Verify only this freshly created synthetic doctor, using the same DB row.
        with SessionLocal() as db:
            row = db.scalar(select(DoctorProfile).where(DoctorProfile.id == doctor["id"]))
            assert row is not None
            row.is_verified = True
            db.commit()
        doctor_headers = register_login_again(client, doctor_headers, f"live-doctor-{suffix}@veyra.test.com")

        manual = check(client.post(f"{BASE}/records", headers=patient_headers, json={
            "record_type": "patient_note", "title": "Synthetic manual allergy note", "summary": "Patient-reported synthetic pollen allergy.",
            "clinical_data": {"allergies": ["pollen"]},
        }), 201, "manual record")
        assert manual["is_patient_verified"] is True and manual["clinical_data"]["provenance"] == "patient_entered"

        with SAMPLE.open("rb") as handle:
            uploaded = check(client.post(f"{BASE}/documents/upload", headers=patient_headers,
                data={"document_type": "prescription"}, files={"file": ("synthetic-rx.png", handle, "image/png")}), 201, "document upload")
        extraction = check(client.post(f"{BASE}/ocr/{uploaded['id']}/process", headers=patient_headers), 200, "PaddleOCR process")
        assert extraction["status"] == "completed" and extraction["ocr_engine_version"].startswith("paddleocr-")
        assert extraction["raw_text"], "PaddleOCR returned no text for uploaded document."
        pending_timeline = check(client.get(f"{BASE}/timeline", headers=patient_headers), 200, "pre-verification timeline")
        assert uploaded["id"] not in str(pending_timeline), "Unverified OCR document leaked into medical timeline."

        fields = extraction.get("structured_fields") or {}
        reviewed = {**fields}
        for key in ("medications", "labs"):
            reviewed[key] = [{**item, "status": "confirmed"} for item in fields.get(key, [])]
        check(client.put(f"{BASE}/ocr/{uploaded['id']}/review", headers=patient_headers, json={"corrected_fields": reviewed}), 200, "patient OCR review")
        verified = check(client.post(f"{BASE}/ocr/{uploaded['id']}/verify", headers=patient_headers, json={
            "title": "Synthetic verified acceptance prescription", "record_type": "prescription", "final_clinical_data": reviewed,
        }), 201, "patient OCR verification")
        assert verified["is_patient_verified"] is True

        consent = check(client.post(f"{BASE}/consents", headers=patient_headers, json={
            "doctor_id": doctor["id"], "scope": "prescriptions:read,medical_timeline:read,safety:read,summary:read",
            "expires_at": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
        }), 201, "grant consent")
        consultation = check(client.post(f"{BASE}/doctor/consultations", headers=doctor_headers, json={
            "patientId": patient["id"], "chiefComplaint": "Synthetic follow-up", "notes": "Synthetic consent-authorized consultation.",
        }), 201, "create consultation")
        prescription = check(client.post(f"{BASE}/doctor/prescriptions", headers=doctor_headers, json={
            "patientId": patient["id"], "medicine": "Synthetic Medicine", "strength": "1 mg", "dosage": "1 tablet",
            "frequency": "Once daily", "duration": "1 day", "instructions": "Synthetic acceptance record only.",
        }), 201, "create doctor prescription")
        patient_consultations = check(client.get(f"{BASE}/consultations", headers=patient_headers), 200, "patient consultations")
        patient_prescriptions = check(client.get(f"{BASE}/prescriptions", headers=patient_headers), 200, "patient prescriptions")
        assert any(item["id"] == consultation["id"] for item in patient_consultations)
        assert any(item["id"] == prescription["id"] for item in patient_prescriptions)
        records = check(client.get(f"{BASE}/doctors/patients/{patient['id']}/records", headers=doctor_headers), 200, "doctor verified records")
        assert any(item["id"] == verified["id"] for item in records)
        assert all(item["is_patient_verified"] for item in records)
        for endpoint in ("timeline", "summary", "safety/alerts"):
            check(client.get(f"{BASE}/{endpoint}", headers=patient_headers), 200, endpoint)

        revoke = check(client.post(f"{BASE}/consents/{consent['id']}/revoke", headers=patient_headers), 200, "revoke consent")
        assert revoke["status"] == "revoked"
        check(client.get(f"{BASE}/doctors/patients/{patient['id']}/records", headers=doctor_headers), 403, "doctor denied after revocation")

    with SessionLocal() as db:
        persisted = db.scalar(select(MedicalRecord).where(MedicalRecord.id == verified["id"]))
        assert persisted and persisted.is_patient_verified and persisted.document_id
        print("PASS: PostgreSQL registration/login, profile, manual record, genuine PaddleOCR upload/review/verification, MI-backed views, consented doctor consultation/prescription visibility, revocation denial and DB persistence.")


def register_login_again(client: httpx.Client, headers: dict[str, str], email: str) -> dict[str, str]:
    response = client.post(f"{BASE}/auth/login", json={"email": email, "password": PASSWORD})
    check(response, 200, "doctor login after verification")
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


if __name__ == "__main__":
    main()
