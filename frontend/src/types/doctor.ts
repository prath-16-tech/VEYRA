import type {
  ConsentCategory,
  MedicalDocument,
  MedicineSafetyAlert,
  PrescriptionRecord,
  TimelineEvent,
} from './patient';

export interface ConsentedPatient {
  id: string;
  fullName: string;
  age: number;
  gender: string;
  bloodGroup?: string;
  accessStatus: 'ACTIVE' | 'EXPIRING_SOON';
  consentExpiresAt: string;
  grantedCategories: ConsentCategory[];
  lastVisitDate: string;
  activeAlertsCount: number | null;
  conditions: string[];
}

export interface PatientRecordBundle {
  patient: ConsentedPatient;
  prescriptions: PrescriptionRecord[];
  documents: MedicalDocument[];
  timeline: TimelineEvent[];
  safetyAlerts: MedicineSafetyAlert[];
  safetyAccessGranted?: boolean;
}

export interface ConsultationNote {
  id: string;
  doctorId?: string;
  patientId: string;
  patientName: string;
  doctorName: string;
  date: string;
  chiefComplaint: string;
  notes: string;
  attributedRecordTitles: string[];
  followUpDate?: string;
}

export interface DoctorPrescriptionDraft {
  patientId: string;
  medicine: string;
  strength: string;
  dosage: string;
  frequency: string;
  duration: string;
  instructions: string;
}
