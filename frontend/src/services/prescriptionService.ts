import { apiClient, USE_MOCK_API } from './apiClient';
import type { DoctorPrescriptionDraft, PrescriptionRecord } from '../types';
import { currentDemoUserId, readDemoValue, writeDemoValue } from './demoStore';

let mockPrescriptions: PrescriptionRecord[] = readDemoValue('prescriptions', [
  {
    id: 'rx_201',
    medicineName: 'Budesonide + Formoterol',
    strength: '200 mcg / 6 mcg',
    prescribingDoctor: 'Dr. Ananya Deshmukh',
    hospitalOrClinic: 'Sahyadri Multispeciality Clinic',
    date: '2026-11-28',
    dosage: '1 inhalation',
    frequency: 'Twice daily',
    duration: '30 days',
    instructions: 'Rinse mouth with water after each inhalation.',
    status: 'Active',
    sourceDocumentId: 'doc_101',
    sourceDocumentTitle: 'Pulmonology Follow-up Prescription',
  },
  {
    id: 'rx_202',
    medicineName: 'Montelukast',
    strength: '10 mg',
    prescribingDoctor: 'Dr. Ananya Deshmukh',
    hospitalOrClinic: 'Sahyadri Multispeciality Clinic',
    date: '2026-11-28',
    dosage: '1 tablet',
    frequency: 'Once at bedtime',
    duration: '15 days',
    instructions: 'Take after dinner.',
    status: 'Completed',
    sourceDocumentId: 'doc_101',
    sourceDocumentTitle: 'Pulmonology Follow-up Prescription',
  },
  {
    id: 'rx_203',
    medicineName: 'Cholecalciferol (Vitamin D3)',
    strength: '60,000 IU',
    prescribingDoctor: 'Dr. Rohan Mehta',
    hospitalOrClinic: 'Deenanath Care Centre',
    date: '2026-12-08',
    dosage: '1 capsule',
    frequency: 'Once weekly',
    duration: '8 weeks',
    instructions: 'Take with a meal containing healthy fats.',
    status: 'Active',
    sourceDocumentId: 'doc_102',
    sourceDocumentTitle: 'Comprehensive Metabolic & Vitamin Panel',
  },
]);

export const prescriptionService = {
  async listPatientPrescriptions(): Promise<PrescriptionRecord[]> {
    if (!USE_MOCK_API) {
      const { data } = await apiClient.get<PrescriptionRecord[]>(
        '/prescriptions'
      );
      return data;
    }
    await new Promise((r) => setTimeout(r, 280));
    const userId = currentDemoUserId();
    return mockPrescriptions.filter((row) => (row.patientId ?? 'pat_01') === userId);
  },

  async createDoctorPrescription(
    draft: DoctorPrescriptionDraft,
    doctorName: string
  ): Promise<PrescriptionRecord> {
    if (!USE_MOCK_API) {
      const { data } = await apiClient.post<PrescriptionRecord>(
        '/doctor/prescriptions',
        draft
      );
      return data;
    }
    await new Promise((r) => setTimeout(r, 450));
    const created: PrescriptionRecord = {
      id: `rx_${Date.now()}`,
      patientId: draft.patientId,
      doctorId: currentDemoUserId() ?? undefined,
      medicineName: draft.medicine,
      strength: draft.strength,
      prescribingDoctor: doctorName,
      date: new Date().toISOString().slice(0, 10),
      dosage: draft.dosage,
      frequency: draft.frequency,
      duration: draft.duration,
      instructions: draft.instructions,
      status: 'Active',
    };
    mockPrescriptions = [created, ...mockPrescriptions];
    writeDemoValue('prescriptions', mockPrescriptions);
    return created;
  },

  async listDoctorPrescriptions(): Promise<PrescriptionRecord[]> {
    if (!USE_MOCK_API) {
      const { data } = await apiClient.get<PrescriptionRecord[]>('/doctor/prescriptions');
      return data;
    }
    const userId = currentDemoUserId();
    return mockPrescriptions.filter((row) => (row.doctorId ?? (row.prescribingDoctor.includes('Rohan') ? 'doc_02' : 'doc_01')) === userId);
  },
};
