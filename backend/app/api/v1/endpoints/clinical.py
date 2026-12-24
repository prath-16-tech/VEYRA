import uuid
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.dependencies import require_patient, require_verified_doctor
from app.db.database import get_db
from app.models.consultation import Consultation, DoctorPrescription
from app.models.doctor import DoctorProfile
from app.models.patient import PatientProfile
from app.models.user import User
from app.schemas.clinical import ConsultationCreate, DoctorPrescriptionCreate
from app.services.audit_service import record_audit_event
from app.services.consent_service import validate_doctor_consent
from fastapi import HTTPException

router = APIRouter(tags=["Consultations and Prescriptions"])


def consultation_out(row: Consultation) -> dict:
    return {"id": str(row.id), "patientId": str(row.patient_id), "patientName": row.patient.user.full_name,
        "doctorName": row.doctor.user.full_name, "date": row.created_at.date().isoformat(),
        "chiefComplaint": row.chief_complaint, "notes": row.notes, "attributedRecordTitles": [],
        "followUpDate": row.follow_up_date.isoformat() if row.follow_up_date else None}


def prescription_out(row: DoctorPrescription) -> dict:
    return {"id": str(row.id), "patientId": str(row.patient_id), "medicineName": row.medicine,
        "strength": row.strength, "prescribingDoctor": row.doctor.user.full_name,
        "hospitalOrClinic": row.doctor.hospital_affiliation, "date": row.created_at.date().isoformat(),
        "dosage": row.dosage, "frequency": row.frequency, "duration": row.duration,
        "instructions": row.instructions, "status": row.status, "provenance": "doctor_authored"}


@router.get("/doctor/consultations")
def list_doctor_consultations(doctor: DoctorProfile = Depends(require_verified_doctor), db: Session = Depends(get_db)):
    rows = db.query(Consultation).filter(Consultation.doctor_id == doctor.id).order_by(Consultation.created_at.desc()).all()
    return [consultation_out(row) for row in rows]


@router.post("/doctor/consultations", status_code=201)
def create_consultation(payload: ConsultationCreate, doctor: DoctorProfile = Depends(require_verified_doctor), db: Session = Depends(get_db)):
    validate_doctor_consent(db, doctor, payload.patientId)
    row = Consultation(patient_id=payload.patientId, doctor_id=doctor.id, chief_complaint=payload.chiefComplaint,
        notes=payload.notes, follow_up_date=payload.followUpDate)
    db.add(row); db.commit(); db.refresh(row)
    record_audit_event(db, action="consultation.create", resource_type="consultation", resource_id=str(row.id), actor_user_id=doctor.user_id, actor_role="doctor", details={"patient_id": str(row.patient_id)})
    return consultation_out(row)


@router.get("/doctor/prescriptions")
def list_doctor_prescriptions(doctor: DoctorProfile = Depends(require_verified_doctor), db: Session = Depends(get_db)):
    rows = db.query(DoctorPrescription).filter(DoctorPrescription.doctor_id == doctor.id).order_by(DoctorPrescription.created_at.desc()).all()
    return [prescription_out(row) for row in rows]


@router.post("/doctor/prescriptions", status_code=201)
def create_doctor_prescription(payload: DoctorPrescriptionCreate, doctor: DoctorProfile = Depends(require_verified_doctor), db: Session = Depends(get_db)):
    validate_doctor_consent(db, doctor, payload.patientId, required_scope="prescriptions:read")
    row = DoctorPrescription(patient_id=payload.patientId, doctor_id=doctor.id, medicine=payload.medicine,
        strength=payload.strength, dosage=payload.dosage, frequency=payload.frequency, duration=payload.duration,
        instructions=payload.instructions)
    db.add(row); db.commit(); db.refresh(row)
    record_audit_event(db, action="prescription.doctor_create", resource_type="doctor_prescription", resource_id=str(row.id), actor_user_id=doctor.user_id, actor_role="doctor", details={"patient_id": str(row.patient_id)})
    return prescription_out(row)


@router.get("/consultations")
def list_patient_consultations(patient: PatientProfile = Depends(require_patient), db: Session = Depends(get_db)):
    rows = db.query(Consultation).filter(Consultation.patient_id == patient.id).order_by(Consultation.created_at.desc()).all()
    return [consultation_out(row) for row in rows]


@router.get("/doctors/patients/{patient_id}/prescriptions")
def list_consented_patient_prescriptions(patient_id: uuid.UUID, doctor: DoctorProfile = Depends(require_verified_doctor), db: Session = Depends(get_db)):
    patient = db.query(PatientProfile).filter(PatientProfile.id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    validate_doctor_consent(db, doctor, patient.id, required_scope="prescriptions:read")
    rows = db.query(DoctorPrescription).filter(DoctorPrescription.patient_id == patient.id).order_by(DoctorPrescription.created_at.desc()).all()
    record_audit_event(db, action="doctor.prescriptions.access", resource_type="patient_profile", resource_id=str(patient.id), actor_user_id=doctor.user_id, actor_role="doctor", details={"records_returned": len(rows)})
    return [prescription_out(row) for row in rows]
