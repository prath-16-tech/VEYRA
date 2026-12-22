import { apiClient, setApiAccessToken } from './apiClient';
import { parseMedicines } from './pdfExtract';
import type { AuthSession, LoginPayload, RegisterPayload } from '../types/auth';
import type { MedicalDocument } from '../types/patient';

/** Calls to the VEYRA FastAPI backend, translated into the shapes the pages use. */
export async function login(payload: LoginPayload): Promise<AuthSession> {
  const { data: tokens } = await apiClient.post('/auth/login', { email: payload.email, password: payload.password });
  setApiAccessToken(tokens.access_token);
  const { data: me } = await apiClient.get('/auth/me');
  const user = {
    id: me.id, email: me.email, fullName: me.full_name, username: me.email, createdAt: new Date().toISOString(),
    ...(me.role === 'doctor'
      ? { role: 'DOCTOR' as const, medicalRegistrationNumber: '', speciality: '', hospitalOrClinic: '', verificationStatus: 'PENDING' as const }
      : { role: 'PATIENT' as const, dateOfBirth: '', contactNumber: '', allergies: [], chronicConditions: [] }),
  };
  return { user, accessToken: tokens.access_token, isMockSession: false };
}

export async function register(p: RegisterPayload): Promise<AuthSession> {
  const common = { email: p.email, password: p.password, full_name: p.fullName };
  if (p.role === 'PATIENT') {
    await apiClient.post('/auth/register/patient', { ...common, phone: p.contactNumber });
  } else {
    await apiClient.post('/auth/register/doctor', {
      ...common, specialization: p.speciality, registration_number: p.medicalRegistrationNumber, hospital_affiliation: p.hospitalOrClinic,
    });
  }
  return login({ email: p.email, password: p.password });
}

async function toDocument(d: any): Promise<MedicalDocument> {
  // A document without an OCR result yet answers 404.
  const ocr = await apiClient.get(`/ocr/${d.id}`).then((r) => r.data).catch(() => null);
  const fields = ocr?.patient_corrected_fields?.medications ? ocr.patient_corrected_fields : ocr?.structured_fields ?? {};
  let medications = (fields.medications ?? []).map((m: any) => ({
    id: m.id, medicineName: m.medicineName ?? '', strength: m.strength ?? '', dosage: m.dosage ?? '',
    frequency: m.frequency ?? '', duration: m.duration ?? '', confidence: m.confidence ?? 0,
    uncertain: m.uncertain, status: m.status ?? 'pending',
  }));
  // The OCR engine skips plain table rows (no "Tab."/"Cap."), so read those from its text.
  if (!medications.length) medications = parseMedicines((ocr?.raw_text ?? '').split('\n'));
  return {
    id: d.id,
    title: d.original_filename.replace(/\.[^/.]+$/, ''),
    documentType: d.document_type,
    documentDate: d.created_at.slice(0, 10),
    uploadedAt: d.created_at,
    fileName: d.original_filename,
    fileSizeKb: Math.round(d.file_size_bytes / 1024),
    mimeType: d.mime_type,
    verificationStatus: d.status === 'verified' ? 'VERIFIED' : 'PENDING_REVIEW',
    ocrSummary: ocr?.error_message || `OCR found ${medications.length} medicines. Check each one against the document.`,
    extractedMedications: medications,
    extractedLabs: (fields.labs ?? []).map((l: any) => ({ ...l, status: l.status ?? 'pending' })),
  };
}

export async function listDocuments() {
  const { data } = await apiClient.get('/documents');
  return Promise.all(data.map(toDocument)) as Promise<MedicalDocument[]>;
}

export async function uploadDocument(file: File, documentType: string) {
  const form = new FormData();
  form.append('file', file);
  form.append('document_type', documentType);
  const { data } = await apiClient.post('/documents/upload', form, { headers: { 'Content-Type': 'multipart/form-data' } });
  await apiClient.post(`/ocr/${data.id}/process`);
  return toDocument((await apiClient.get(`/documents/${data.id}`)).data);
}

export async function verifyDocument(id: string, payload: { medications: unknown[]; labs: unknown[]; verificationStatus: string }) {
  const { data: d } = await apiClient.get(`/documents/${id}`);
  const clinical = { medications: payload.medications, labs: payload.labs };
  if (payload.verificationStatus === 'VERIFIED') {
    await apiClient.post(`/ocr/${id}/verify`, {
      title: d.original_filename, record_type: d.document_type === 'Lab report' ? 'lab_report' : 'prescription', final_clinical_data: clinical,
    });
  } else {
    await apiClient.put(`/ocr/${id}/review`, { corrected_fields: clinical });
  }
  return toDocument((await apiClient.get(`/documents/${id}`)).data);
}
