export type DocumentType =
  | 'Prescription'
  | 'Lab report'
  | 'Medical report'
  | 'Discharge summary'
  | 'Other';

export type VerificationStatus = 'PENDING_REVIEW' | 'VERIFIED' | 'REJECTED';

export interface OCRExtractedMedication {
  id: string;
  medicineName: string;
  strength: string;
  dosage: string;
  frequency: string;
  duration: string;
  confidence: number;
  uncertain?: boolean;
  status: 'pending' | 'confirmed' | 'edited' | 'rejected';
}

export interface OCRExtractedLab {
  id: string;
  testName: string;
  result: string;
  units: string;
  referenceRange?: string;
  confidence: number;
  uncertain?: boolean;
  status: 'pending' | 'confirmed' | 'edited' | 'rejected';
}

export interface OCRPatientDetails {
  name: string;
  patientId: string;
  age: string;
  gender: string;
}

export interface MedicalDocument {
  id: string;
  title: string;
  documentType: DocumentType;
  documentDate: string;
  uploadedAt: string;
  fileName: string;
  fileSizeKb: number;
  mimeType: string;
  previewUrl?: string;
  verificationStatus: VerificationStatus;
  ocrSummary?: string;
  extractedMedications: OCRExtractedMedication[];
  extractedLabs: OCRExtractedLab[];
  rawText?: string;
  extractionProvenance?: string;
  patientDetails?: OCRPatientDetails;
  parserFlags?: string[];
  confidenceScore?: number;
}

export interface PrescriptionRecord {
  id: string;
  patientId?: string;
  doctorId?: string;
  medicineName: string;
  strength: string;
  prescribingDoctor: string;
  hospitalOrClinic?: string;
  date: string;
  dosage: string;
  frequency: string;
  duration: string;
  instructions?: string;
  status: 'Active' | 'Completed' | 'Discontinued';
  sourceDocumentId?: string;
  sourceDocumentTitle?: string;
}

export type TimelineEventType =
  | 'PRESCRIPTION'
  | 'LAB_REPORT'
  | 'CONSULTATION'
  | 'VERIFIED_RECORD';

export interface TimelineEvent {
  id: string;
  type: TimelineEventType;
  title: string;
  subtitle: string;
  date: string;
  provider?: string;
  verified: boolean;
  sourceDocumentId?: string;
  tags: string[];
}

export type SafetyAlertSeverity = 'HIGH' | 'MODERATE' | 'INFO';
export type SafetyAlertCategory =
  | 'Duplicate active ingredients'
  | 'Documented drug interactions'
  | 'Allergy cross-check';

export interface MedicineSafetyAlert {
  id: string;
  severity: SafetyAlertSeverity;
  category: SafetyAlertCategory;
  title: string;
  involvedMedicines: string[];
  reason: string;
  evidenceSource: string;
  reviewStatus: 'Pending Review' | 'Acknowledged by Doctor' | 'Resolved';
  detectedAt: string;
}

export interface HealthSummaryCitation {
  statement: string;
  sourceDocumentId: string;
  sourceDocumentTitle: string;
  date: string;
}

export interface AIHealthSummary {
  generatedAt: string;
  patientName: string;
  english: {
    overview: string;
    keyFindings: string[];
    labExplanations: { test: string; value: string; explanation: string }[];
    medicationHistory: string[];
  };
  hindi: {
    overview: string;
    keyFindings: string[];
    labExplanations: { test: string; value: string; explanation: string }[];
    medicationHistory: string[];
  };
  citations: HealthSummaryCitation[];
  disclaimer: string;
}

export type ConsentCategory =
  | 'Prescriptions'
  | 'Lab Reports'
  | 'Medical Timeline'
  | 'Medicine Safety Alerts'
  | 'AI Health Summary';

export interface ConsentGrant {
  id: string;
  patientId?: string;
  doctorId: string;
  doctorName: string;
  doctorSpeciality: string;
  hospitalOrClinic: string;
  categories: ConsentCategory[];
  grantedAt: string;
  expiresAt: string;
  status: 'ACTIVE' | 'REVOKED' | 'EXPIRED';
}

export interface ConsentAuditEntry {
  id: string;
  action: 'GRANTED' | 'REVOKED' | 'ACCESSED' | 'EXPIRED';
  doctorName: string;
  timestamp: string;
  details: string;
}
