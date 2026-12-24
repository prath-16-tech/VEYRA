import type { AIHealthSummary, MedicineSafetyAlert } from '../types';
import { currentDemoUserId, readDemoValue } from './demoStore';
import { documentService } from './documentService';

export interface DemoAnalysis { summary: AIHealthSummary; safetyAlerts: MedicineSafetyAlert[] }

export async function analyzeDemoPatient(): Promise<DemoAnalysis> {
  const userId = currentDemoUserId() ?? 'pat_01';
  const session = JSON.parse(sessionStorage.getItem('veyra_session_v1') || 'null') as { user?: { fullName?: string; allergies?: string[] } } | null;
  const documents = await documentService.listDocuments();
  const manual = readDemoValue<Array<{ id: string; title: string; summary: string; record_date: string; clinical_data: Record<string, any> }>>(`manual-records:${userId}`, []);
  const records: Array<Record<string, any>> = documents.filter((doc) => doc.verificationStatus === 'VERIFIED').map((doc) => ({
    id: doc.id, patient_id: userId, document_id: doc.id, document_title: doc.fileName,
    record_type: doc.documentType === 'Lab report' ? 'lab_report' : doc.documentType === 'Prescription' ? 'prescription' : 'other', title: doc.title,
    clinical_data: { medications: doc.extractedMedications.map((item) => ({ medicine_name: item.medicineName, strength: item.strength, dosage: item.dosage, frequency: item.frequency, duration: item.duration, status: 'active', verification_status: 'verified' })), labs: doc.extractedLabs.map((item) => ({ test_name: item.testName, result: item.result, units: item.units, reference_range: item.referenceRange, verification_status: 'verified' })) },
    record_date: doc.documentDate, is_patient_verified: true, verification_status: 'verified', verified_at: doc.uploadedAt,
  }));
  records.push(...manual.map((item) => ({ id: item.id, patient_id: userId, record_type: 'patient_note', title: item.title,
    summary: item.summary, clinical_data: item.clinical_data, record_date: item.record_date, is_patient_verified: true,
    verification_status: 'verified', verified_at: item.record_date })));
  const allergies = (session?.user?.allergies ?? []).map((substance) => ({ substance, verification_status: 'verified' }));
  const base = import.meta.env.VITE_MEDICAL_INTELLIGENCE_URL || 'http://localhost:8002';
  let response: Response;
  try {
    response = await fetch(`${base}/analyze`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ patient_id: userId, patient_name: session?.user?.fullName ?? 'Demo Patient', records, allergies }),
      signal: AbortSignal.timeout(30000) });
  } catch (error) { throw new Error(`Demo Medical Intelligence unavailable: ${error instanceof Error ? error.message : 'network error'}`); }
  const result = await response.json();
  if (!response.ok || result.status !== 'completed') throw new Error(result.detail ?? 'Demo Medical Intelligence analysis failed.');
  if (result.verified_records_evaluated !== records.length || result.safety?.unverified_records_excluded !== 0) {
    throw new Error('Demo analysis did not confirm its verified-record input count.');
  }
  const summary = result.summary;
  return {
    summary: {
      generatedAt: summary.generatedAt, patientName: summary.patientName,
      english: summary.english, hindi: summary.hindi,
      citations: (summary.citations ?? []).map((citation: any) => ({ statement: citation.statement,
        sourceDocumentId: citation.sourceDocumentId ?? citation.sourceRecordId,
        sourceDocumentTitle: citation.sourceDocumentTitle ?? 'Verified demo record', date: citation.date ?? '' })),
      disclaimer: summary.disclaimer,
    },
    safetyAlerts: result.safety?.frontend_alerts ?? [],
  };
}
