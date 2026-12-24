import { apiClient, USE_MOCK_API } from './apiClient';
import type {
  ConsentedPatient,
  ConsultationNote,
  PatientRecordBundle,
} from '../types';
import { currentDemoUserId, readDemoValue, writeDemoValue } from './demoStore';

const MOCK_CONSENTED_PATIENTS: ConsentedPatient[] = [
  {
    id: 'pat_01',
    fullName: 'Aarav Kulkarni',
    age: 30,
    gender: 'Male',
    bloodGroup: 'O+',
    accessStatus: 'ACTIVE',
    consentExpiresAt: '2027-01-15T23:59:59Z',
    grantedCategories: [
      'Prescriptions',
      'Lab Reports',
      'Medical Timeline',
      'Medicine Safety Alerts',
    ],
    lastVisitDate: '2026-12-08',
    activeAlertsCount: 1,
    conditions: ['Mild Asthma', 'Vitamin D Deficiency'],
  },
  {
    id: 'pat_02',
    fullName: 'Priya Sharma',
    age: 44,
    gender: 'Female',
    bloodGroup: 'B+',
    accessStatus: 'EXPIRING_SOON',
    consentExpiresAt: '2026-12-23T23:59:59Z',
    grantedCategories: ['Prescriptions', 'Lab Reports'],
    lastVisitDate: '2026-12-02',
    activeAlertsCount: 0,
    conditions: ['Hypothyroidism'],
  },
  {
    id: 'pat_03',
    fullName: 'Vikram Joshi',
    age: 57,
    gender: 'Male',
    bloodGroup: 'A+',
    accessStatus: 'ACTIVE',
    consentExpiresAt: '2027-02-01T23:59:59Z',
    grantedCategories: [
      'Prescriptions',
      'Lab Reports',
      'Medical Timeline',
      'Medicine Safety Alerts',
      'AI Health Summary',
    ],
    lastVisitDate: '2026-12-11',
    activeAlertsCount: 2,
    conditions: ['Type 2 Diabetes', 'Hypertension'],
  },
];

let MOCK_CONSULTATIONS: ConsultationNote[] = readDemoValue('consultations', [
  {
    id: 'cons_01',
    patientId: 'pat_01',
    patientName: 'Aarav Kulkarni',
    doctorName: 'Dr. Ananya Deshmukh',
    date: '2026-12-08',
    chiefComplaint: 'Seasonal wheezing & Vitamin D review',
    notes:
      'Inhaler adherence is good. Continue Budesonide/Formoterol twice daily and initiate weekly Cholecalciferol 60,000 IU for 8 weeks.',
    attributedRecordTitles: [
      'Comprehensive Metabolic & Vitamin Panel',
      'Pulmonology Follow-up Prescription',
    ],
    followUpDate: '2027-01-10',
  },
  {
    id: 'cons_02',
    patientId: 'pat_03',
    patientName: 'Vikram Joshi',
    doctorName: 'Dr. Ananya Deshmukh',
    date: '2026-12-11',
    chiefComplaint: 'Routine BP & glycemic check',
    notes:
      'Home BP readings averaging 128/80 mmHg. Continue current regimen and recheck fasting lipid profile next month.',
    attributedRecordTitles: ['Q4 Cardiology Lipid Panel'],
    followUpDate: '2027-01-12',
  },
]);

export const doctorService = {
  async updateMyProfile(payload: { specialization?: string; hospital_affiliation?: string; phone?: string }): Promise<void> {
    if (!USE_MOCK_API) { await apiClient.put('/doctors/me', payload); return; }
    writeDemoValue(`profile:${currentDemoUserId() ?? 'doc_01'}`, payload);
  },
  async listConsentedPatients(): Promise<ConsentedPatient[]> {
    if (!USE_MOCK_API) {
      const { data } = await apiClient.get<ConsentedPatient[]>(
        '/doctors/patients'
      );
      return data;
    }
    await new Promise((r) => setTimeout(r, 300));
    const doctorId = currentDemoUserId();
    const grants = readDemoValue<Array<{ doctorId: string; id: string; patientId?: string; expiresAt: string; status: string }>>('consents', []);
    const activePatientIds = new Set<string>(grants.filter((grant) => grant.doctorId === doctorId && grant.status === 'ACTIVE' && new Date(grant.expiresAt).getTime() > Date.now()).map((grant) => grant.patientId ?? (grant.id === 'con_03' ? 'pat_03' : 'pat_01')));
    return MOCK_CONSENTED_PATIENTS.filter((patient) => activePatientIds.has(patient.id));
  },

  async getPatientRecords(patientId: string): Promise<PatientRecordBundle> {
    if (!USE_MOCK_API) {
      const [patients, response, doctorRx] = await Promise.all([
        this.listConsentedPatients(), apiClient.get<any[]>(`/doctors/patients/${patientId}/records`),
        apiClient.get<any[]>(`/doctors/patients/${patientId}/prescriptions`),
      ]);
      const patient = patients.find((item) => item.id === patientId);
      if (!patient) throw new Error('Patient is no longer in your active consent directory.');
      const records = response.data;
      const prescriptions = [...records.flatMap((record) => (record.clinical_data?.medications ?? []).map((med: any, index: number) => ({
        id: `${record.id}-${index}`, medicineName: med.medicineName ?? med.medicine_name ?? '', strength: med.strength ?? '',
        prescribingDoctor: record.provider ?? '', date: record.record_date.slice(0, 10), dosage: med.dosage ?? '',
        frequency: med.frequency ?? '', duration: med.duration ?? '', instructions: med.instructions,
        status: 'Active' as const, sourceDocumentId: record.document_id, sourceDocumentTitle: record.title,
      }))), ...doctorRx.data];
      const documents = records.map((record) => ({
        id: record.id, title: record.title, documentType: record.record_type, documentDate: record.record_date.slice(0, 10),
        uploadedAt: record.created_at, fileName: record.title, fileSizeKb: 0, mimeType: 'application/octet-stream',
        verificationStatus: 'VERIFIED' as const, extractedMedications: [],
        extractedLabs: (record.clinical_data?.labs ?? []).map((lab: any, index: number) => ({
          id: `${record.id}-lab-${index}`, testName: lab.testName ?? lab.test_name ?? '', result: String(lab.result ?? ''),
          units: lab.units ?? '', referenceRange: lab.referenceRange ?? lab.reference_range, confidence: 1, status: 'confirmed' as const,
        })),
      }));
      const safetyAccessGranted = patient.grantedCategories.includes('Medicine Safety Alerts');
      let safetyAlerts: PatientRecordBundle['safetyAlerts'] = [];
      if (safetyAccessGranted) {
        const { data } = await apiClient.get<PatientRecordBundle['safetyAlerts']>(`/doctors/patients/${patientId}/safety`);
        safetyAlerts = data;
      }
      const timeline = records.map((record) => ({ id: record.id, type: record.record_type === 'lab_report' ? 'LAB_REPORT' as const : 'VERIFIED_RECORD' as const,
        title: record.title, subtitle: record.summary ?? '', date: record.record_date.slice(0, 10), verified: true,
        sourceDocumentId: record.document_id ?? undefined, tags: ['Verified'] }));
      return { patient, prescriptions, documents, timeline, safetyAlerts, safetyAccessGranted };
    }
    await new Promise((r) => setTimeout(r, 350));
    const patient = MOCK_CONSENTED_PATIENTS.find((p) => p.id === patientId);
    if (!patient || !(await this.listConsentedPatients()).some((item) => item.id === patientId)) throw new Error('Patient access is unavailable because active demo consent is missing or expired.');

    return {
      patient,
      prescriptions: [
        {
          id: 'drx_1',
          medicineName:
            patient.id === 'pat_03' ? 'Metformin XR' : 'Budesonide + Formoterol',
          strength: patient.id === 'pat_03' ? '500 mg' : '200 mcg / 6 mcg',
          prescribingDoctor: 'Dr. Ananya Deshmukh',
          date: patient.lastVisitDate,
          dosage: patient.id === 'pat_03' ? '1 tablet' : '1 inhalation',
          frequency: 'Twice daily',
          duration: '30 days',
          status: 'Active',
          sourceDocumentTitle: 'Verified Clinic Prescription',
        },
      ],
      documents: [
        {
          id: 'ddoc_1',
          title: 'Verified Lab Panel',
          documentType: 'Lab report',
          documentDate: patient.lastVisitDate,
          uploadedAt: `${patient.lastVisitDate}T10:00:00Z`,
          fileName: `${patient.fullName.toLowerCase().replace(/\s+/g, '_')}_labs.pdf`,
          fileSizeKb: 540,
          mimeType: 'application/pdf',
          verificationStatus: 'VERIFIED',
          extractedMedications: [],
          extractedLabs: [
            {
              id: 'dlab_1',
              testName: patient.id === 'pat_03' ? 'HbA1c' : '25-Hydroxy Vitamin D',
              result: patient.id === 'pat_03' ? '6.6' : '21.4',
              units: patient.id === 'pat_03' ? '%' : 'ng/mL',
              confidence: 0.97,
              status: 'confirmed',
            },
          ],
        },
      ],
      timeline: [
        {
          id: 'dtl_1',
          type: 'CONSULTATION',
          title: 'Latest Consented Consultation',
          subtitle: `Reviewed ${patient.grantedCategories.join(', ')}`,
          date: patient.lastVisitDate,
          provider: 'Dr. Ananya Deshmukh',
          verified: true,
          tags: ['Consented', 'Verified'],
        },
      ],
      safetyAlerts:
      (patient.activeAlertsCount ?? 0) > 0
          ? [
              {
                id: 'dsa_1',
                severity: 'MODERATE',
                category: 'Allergy cross-check',
                title: 'Documented Allergy Cross-Check Active',
                involvedMedicines: ['Penicillin-class antibiotics'],
                reason:
                  'Patient has a verified allergy flag in their profile. Avoid beta-lactam prescribing.',
                evidenceSource: 'VEYRA Safety Rule Engine',
                reviewStatus: 'Acknowledged by Doctor',
                detectedAt: '2026-12-08T09:00:00Z',
              },
            ]
          : [],
    };
  },

  async listConsultations(): Promise<ConsultationNote[]> {
    if (!USE_MOCK_API) {
      const { data } = await apiClient.get<ConsultationNote[]>(
        '/doctor/consultations'
      );
      return data;
    }
    await new Promise((r) => setTimeout(r, 250));
    const userId = currentDemoUserId();
    if (userId?.startsWith('pat_')) return MOCK_CONSULTATIONS.filter((note) => note.patientId === userId);
    return MOCK_CONSULTATIONS.filter((note) => (note.doctorId ?? 'doc_01') === userId);
  },

  async listPatientConsultations(): Promise<ConsultationNote[]> {
    if (!USE_MOCK_API) {
      const { data } = await apiClient.get<ConsultationNote[]>('/consultations');
      return data;
    }
    return [...MOCK_CONSULTATIONS];
  },

  async addConsultationNote(
    note: Omit<ConsultationNote, 'id'>
  ): Promise<ConsultationNote> {
    if (!USE_MOCK_API) {
      const { data } = await apiClient.post<ConsultationNote>(
        '/doctor/consultations',
        note
      );
      return data;
    }
    await new Promise((r) => setTimeout(r, 350));
    if (!(await this.listConsentedPatients()).some((patient) => patient.id === note.patientId)) throw new Error('Active patient consent is required before logging a consultation.');
    const created: ConsultationNote = {
      ...note,
      doctorId: currentDemoUserId() ?? undefined,
      id: `cons_${Date.now()}`,
    };
    MOCK_CONSULTATIONS = [created, ...MOCK_CONSULTATIONS];
    writeDemoValue('consultations', MOCK_CONSULTATIONS);
    return created;
  },
};
