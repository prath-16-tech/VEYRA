from datetime import datetime, timedelta, timezone
from io import BytesIO

from app.models.doctor import DoctorProfile
from app.models.user import User


def _register_and_login_patient(client, email: str, password: str = "StrongPass123!", name: str = "Test Patient"):
    reg = client.post(
        "/api/v1/auth/register/patient",
        json={"email": email, "password": password, "full_name": name, "phone": "9999999999"},
    )
    assert reg.status_code == 201, reg.text
    login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    tokens = login.json()
    return reg.json(), tokens["access_token"], tokens["refresh_token"]


def _register_and_login_doctor(
    client,
    db_session,
    email: str,
    reg_no: str,
    password: str = "DoctorPass123!",
    verify: bool = True,
):
    reg = client.post(
        "/api/v1/auth/register/doctor",
        json={
            "email": email,
            "password": password,
            "full_name": "Dr. Test",
            "specialization": "Cardiology",
            "registration_number": reg_no,
            "hospital_affiliation": "City Hospital",
        },
    )
    assert reg.status_code == 201, reg.text
    if verify:
        user = db_session.query(User).filter(User.email == email).first()
        doc = db_session.query(DoctorProfile).filter(DoctorProfile.user_id == user.id).first()
        doc.is_verified = True
        db_session.commit()

    login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    return reg.json(), login.json()["access_token"]


def test_health_and_docs(client):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    docs = client.get("/docs")
    assert docs.status_code == 200


def test_auth_login_refresh_logout_and_invalid(client):
    _, access, refresh = _register_and_login_patient(client, "auth_p1@example.com")

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me.status_code == 200
    assert me.json()["email"] == "auth_p1@example.com"

    bad_login = client.post("/api/v1/auth/login", json={"email": "auth_p1@example.com", "password": "wrong"})
    assert bad_login.status_code == 401

    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert refreshed.status_code == 200
    assert "access_token" in refreshed.json()

    logout = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {access}"})
    assert logout.status_code == 204

    after_logout = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert after_logout.status_code == 401


def test_patient_and_doctor_profiles_and_role_restrictions(client, db_session):
    _, p_token, _ = _register_and_login_patient(client, "prof_p1@example.com")
    _, d_token = _register_and_login_doctor(client, db_session, "prof_d1@example.com", "REG-1001")

    p_me = client.get("/api/v1/patients/me", headers={"Authorization": f"Bearer {p_token}"})
    assert p_me.status_code == 200
    assert p_me.json()["healthpass_id"].startswith("HP-")

    p_upd = client.put(
        "/api/v1/patients/me",
        headers={"Authorization": f"Bearer {p_token}"},
        json={"blood_group": "O+", "gender": "Female"},
    )
    assert p_upd.status_code == 200
    assert p_upd.json()["blood_group"] == "O+"

    # Doctor cannot access patient profile endpoint
    forbidden = client.get("/api/v1/patients/me", headers={"Authorization": f"Bearer {d_token}"})
    assert forbidden.status_code == 403

    d_me = client.get("/api/v1/doctors/me", headers={"Authorization": f"Bearer {d_token}"})
    assert d_me.status_code == 200
    assert d_me.json()["registration_number"] == "REG-1001"


def test_document_ocr_verification_and_consent_workflow(client, db_session):
    _, p1_token, _ = _register_and_login_patient(client, "flow_p1@example.com")
    _, p2_token, _ = _register_and_login_patient(client, "flow_p2@example.com")
    _, d_token = _register_and_login_doctor(client, db_session, "flow_d1@example.com", "REG-2001", verify=True)

    p1_profile = client.get("/api/v1/patients/me", headers={"Authorization": f"Bearer {p1_token}"}).json()
    d_profile = client.get("/api/v1/doctors/me", headers={"Authorization": f"Bearer {d_token}"}).json()

    # Invalid file type rejected
    bad_upload = client.post(
        "/api/v1/documents/upload",
        headers={"Authorization": f"Bearer {p1_token}"},
        files={"file": ("malware.exe", BytesIO(b"MZ"), "application/x-msdownload")},
    )
    assert bad_upload.status_code == 400

    # Valid PDF upload
    upload = client.post(
        "/api/v1/documents/upload",
        headers={"Authorization": f"Bearer {p1_token}"},
        files={"file": ("lab_report.pdf", BytesIO(b"%PDF-1.4 sample"), "application/pdf")},
        data={"document_type": "lab_report"},
    )
    assert upload.status_code == 201, upload.text
    doc_id = upload.json()["id"]

    # Patient 2 cannot access Patient 1's document
    iso_check = client.get(f"/api/v1/documents/{doc_id}", headers={"Authorization": f"Bearer {p2_token}"})
    assert iso_check.status_code == 404

    # OCR process -> review -> verify
    ocr_proc = client.post(f"/api/v1/ocr/{doc_id}/process", headers={"Authorization": f"Bearer {p1_token}"})
    assert ocr_proc.status_code == 200
    assert ocr_proc.json()["status"] == "completed"

    ocr_rev = client.put(
        f"/api/v1/ocr/{doc_id}/review",
        headers={"Authorization": f"Bearer {p1_token}"},
        json={"corrected_fields": {"hemoglobin": "14.2 g/dL"}},
    )
    assert ocr_rev.status_code == 200
    assert ocr_rev.json()["status"] == "reviewed"

    verify = client.post(
        f"/api/v1/ocr/{doc_id}/verify",
        headers={"Authorization": f"Bearer {p1_token}"},
        json={"title": "CBC Lab Report", "record_type": "lab_report", "summary": "Normal CBC"},
    )
    assert verify.status_code == 201
    assert verify.json()["is_patient_verified"] is True

    # Doctor access WITHOUT consent -> 403
    no_consent = client.get(
        f"/api/v1/doctors/patients/{p1_profile['id']}/records",
        headers={"Authorization": f"Bearer {d_token}"},
    )
    assert no_consent.status_code == 403

    # Patient grants consent
    expires = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
    consent = client.post(
        "/api/v1/consents",
        headers={"Authorization": f"Bearer {p1_token}"},
        json={"doctor_id": d_profile["id"], "scope": "medical_records:read", "expires_at": expires},
    )
    assert consent.status_code == 201
    consent_id = consent.json()["id"]

    # Doctor access WITH valid consent -> 200
    with_consent = client.get(
        f"/api/v1/doctors/patients/{p1_profile['id']}/records",
        headers={"Authorization": f"Bearer {d_token}"},
    )
    assert with_consent.status_code == 200
    assert len(with_consent.json()) == 1

    # Patient revokes consent -> Doctor access denied again
    revoke = client.post(
        f"/api/v1/consents/{consent_id}/revoke",
        headers={"Authorization": f"Bearer {p1_token}"},
    )
    assert revoke.status_code == 200
    assert revoke.json()["status"] == "revoked"

    after_revoke = client.get(
        f"/api/v1/doctors/patients/{p1_profile['id']}/records",
        headers={"Authorization": f"Bearer {d_token}"},
    )
    assert after_revoke.status_code == 403

    # Audit logs recorded
    audits = client.get("/api/v1/audit-logs", headers={"Authorization": f"Bearer {p1_token}"})
    assert audits.status_code == 200
    assert len(audits.json()) >= 4
