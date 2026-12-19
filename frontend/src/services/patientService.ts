import { apiClient, USE_MOCK_API } from './apiClient';
import type { TimelineEvent } from '../types';

const MOCK_TIMELINE: TimelineEvent[] = [
  {
    id: 'tl_01',
    type: 'PRESCRIPTION',
    title: 'Clinic Visit — Upper Respiratory Check',
    subtitle: 'Uploaded prescription pending human OCR verification (2 items detected).',
    date: '2026-12-15',
    provider: 'General Outpatient Clinic',
    verified: false,
    sourceDocumentId: 'doc_103',
    tags: ['Pending Review', 'Prescription'],
  },
  {
    id: 'tl_02',
    type: 'CONSULTATION',
    title: 'Internal Medicine Follow-up',
    subtitle: 'Reviewed Vitamin D insufficiency and confirmed weekly supplementation plan.',
    date: '2026-12-08',
    provider: 'Dr. Ananya Deshmukh',
    verified: true,
    tags: ['Consultation', 'Verified'],
  },
  {
    id: 'tl_03',
    type: 'LAB_REPORT',
    title: 'Comprehensive Metabolic & Vitamin Panel',
    subtitle: 'HbA1c 5.3% (Normal) • 25-OH Vitamin D 21.4 ng/mL (Insufficient).',
    date: '2026-12-06',
    provider: 'SRL Diagnostics',
    verified: true,
    sourceDocumentId: 'doc_102',
    tags: ['Lab Report', 'Verified'],
  },
  {
    id: 'tl_04',
    type: 'VERIFIED_RECORD',
    title: 'Pulmonology Maintenance Plan',
    subtitle: 'Budesonide + Formoterol inhaler and 15-day Montelukast course verified.',
    date: '2026-11-28',
    provider: 'Dr. Ananya Deshmukh',
    verified: true,
    sourceDocumentId: 'doc_101',
    tags: ['Prescription', 'Verified'],
  },
];

export const patientService = {
  async getTimeline(): Promise<TimelineEvent[]> {
    if (!USE_MOCK_API) {
      const { data } = await apiClient.get<TimelineEvent[]>('/patient/timeline');
      return data;
    }
    await new Promise((r) => setTimeout(r, 250));
    return [...MOCK_TIMELINE];
  },
};
