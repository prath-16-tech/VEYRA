import { apiClient, USE_MOCK_API } from './apiClient';
import type {
  DocumentType,
  MedicalDocument,
  OCRExtractedLab,
  OCRExtractedMedication,
  VerificationStatus,
} from '../types';

const INITIAL_DOCUMENTS: MedicalDocument[] = [
  {
    id: 'doc_101',
    title: 'Pulmonology Follow-up Prescription',
    documentType: 'Prescription',
    documentDate: '2026-11-28',
    uploadedAt: '2026-11-28T11:20:00Z',
    fileName: 'pulmonology_rx_nov2026.pdf',
    fileSizeKb: 420,
    mimeType: 'application/pdf',
    verificationStatus: 'VERIFIED',
    ocrSummary: 'Maintenance inhaler and short-course antihistamine verified by patient.',
    extractedMedications: [
      {
        id: 'med_1',
        medicineName: 'Budesonide + Formoterol',
        strength: '200 mcg / 6 mcg',
        dosage: '1 inhalation',
        frequency: 'Twice daily',
        duration: '30 days',
        confidence: 0.96,
        status: 'confirmed',
      },
      {
        id: 'med_2',
        medicineName: 'Montelukast',
        strength: '10 mg',
        dosage: '1 tablet',
        frequency: 'Once at bedtime',
        duration: '15 days',
        confidence: 0.93,
        status: 'confirmed',
      },
    ],
    extractedLabs: [],
  },
  {
    id: 'doc_102',
    title: 'Comprehensive Metabolic & Vitamin Panel',
    documentType: 'Lab report',
    documentDate: '2026-12-06',
    uploadedAt: '2026-12-06T16:40:00Z',
    fileName: 'metabolic_panel_dec2026.pdf',
    fileSizeKb: 785,
    mimeType: 'application/pdf',
    verificationStatus: 'VERIFIED',
    ocrSummary: 'HbA1c within normal range; Vitamin D3 remains mildly below target.',
    extractedMedications: [],
    extractedLabs: [
      {
        id: 'lab_1',
        testName: '25-Hydroxy Vitamin D',
        result: '21.4',
        units: 'ng/mL',
        referenceRange: '30 - 100 ng/mL',
        confidence: 0.97,
        status: 'confirmed',
      },
      {
        id: 'lab_2',
        testName: 'HbA1c',
        result: '5.3',
        units: '%',
        referenceRange: '4.0 - 5.6 %',
        confidence: 0.98,
        status: 'confirmed',
      },
    ],
  },
  {
    id: 'doc_103',
    title: 'General Clinic Prescription (Pending Verification)',
    documentType: 'Prescription',
    documentDate: '2026-12-15',
    uploadedAt: '2026-12-15T14:10:00Z',
    fileName: 'clinic_rx_dec15.jpg',
    fileSizeKb: 610,
    mimeType: 'image/jpeg',
    verificationStatus: 'PENDING_REVIEW',
    ocrSummary: 'OCR detected 2 medications. One strength field has low confidence and needs human review.',
    extractedMedications: [
      {
        id: 'med_3',
        medicineName: 'Azithromycin',
        strength: '500 mg',
        dosage: '1 tablet',
        frequency: 'Once daily',
        duration: '5 days',
        confidence: 0.91,
        status: 'pending',
      },
      {
        id: 'med_4',
        medicineName: 'Paracetamol + Caffeine',
        strength: '650 mg (?)',
        dosage: '1 tablet',
        frequency: 'SOS (max 3/day)',
        duration: '3 days',
        confidence: 0.64,
        uncertain: true,
        status: 'pending',
      },
    ],
    extractedLabs: [],
  },
];

let mockDocumentsStore = [...INITIAL_DOCUMENTS];

export const documentService = {
  async listDocuments(): Promise<MedicalDocument[]> {
    if (!USE_MOCK_API) {
      const { data } = await apiClient.get<MedicalDocument[]>('/documents');
      return data;
    }
    await new Promise((r) => setTimeout(r, 300));
    return [...mockDocumentsStore];
  },

  async uploadDocument(params: {
    file: File;
    documentType: DocumentType;
    documentDate: string;
    title?: string;
    onProgress?: (pct: number) => void;
  }): Promise<MedicalDocument> {
    if (!USE_MOCK_API) {
      const formData = new FormData();
      formData.append('file', params.file);
      formData.append('document_type', params.documentType);
      formData.append('document_date', params.documentDate);
      if (params.title) formData.append('title', params.title);

      const { data } = await apiClient.post<MedicalDocument>(
        '/documents/upload',
        formData,
        {
          headers: { 'Content-Type': 'multipart/form-data' },
          onUploadProgress: (evt) => {
            if (evt.total && params.onProgress) {
              params.onProgress(Math.round((evt.loaded * 100) / evt.total));
            }
          },
        }
      );
      return data;
    }

    for (const step of [20, 48, 76, 100]) {
      await new Promise((r) => setTimeout(r, 180));
      params.onProgress?.(step);
    }

    const isLab = params.documentType === 'Lab report';
    const previewUrl = params.file.type.startsWith('image/')
      ? URL.createObjectURL(params.file)
      : undefined;

    const newDoc: MedicalDocument = {
      id: `doc_${Date.now()}`,
      title: params.title?.trim() || params.file.name.replace(/\.[^/.]+$/, ''),
      documentType: params.documentType,
      documentDate: params.documentDate,
      uploadedAt: new Date().toISOString(),
      fileName: params.file.name,
      fileSizeKb: Math.max(12, Math.round(params.file.size / 1024)),
      mimeType: params.file.type || 'application/pdf',
      previewUrl,
      verificationStatus: 'PENDING_REVIEW',
      ocrSummary:
        'OCR extraction complete (Demo). Review and confirm every field before saving to your verified record.',
      extractedMedications: isLab
        ? []
        : [
            {
              id: `med_${Date.now()}_1`,
              medicineName: 'Cholecalciferol (Vitamin D3)',
              strength: '60,000 IU',
              dosage: '1 sachet',
              frequency: 'Once weekly',
              duration: '8 weeks',
              confidence: 0.94,
              status: 'pending',
            },
            {
              id: `med_${Date.now()}_2`,
              medicineName: 'Cetirizine',
              strength: '10 mg (?)',
              dosage: '1 tablet',
              frequency: 'Once nightly',
              duration: '7 days',
              confidence: 0.68,
              uncertain: true,
              status: 'pending',
            },
          ],
      extractedLabs: isLab
        ? [
            {
              id: `lab_${Date.now()}_1`,
              testName: 'Fasting Blood Glucose',
              result: '92',
              units: 'mg/dL',
              referenceRange: '70 - 99 mg/dL',
              confidence: 0.95,
              status: 'pending',
            },
            {
              id: `lab_${Date.now()}_2`,
              testName: 'Serum Ferritin',
              result: '38 (?)',
              units: 'ng/mL',
              referenceRange: '30 - 400 ng/mL',
              confidence: 0.66,
              uncertain: true,
              status: 'pending',
            },
          ]
        : [],
    };

    mockDocumentsStore = [newDoc, ...mockDocumentsStore];
    return newDoc;
  },

  async verifyDocumentOcr(
    documentId: string,
    payload: {
      medications: OCRExtractedMedication[];
      labs: OCRExtractedLab[];
      verificationStatus: VerificationStatus;
    }
  ): Promise<MedicalDocument> {
    if (!USE_MOCK_API) {
      const { data } = await apiClient.put<MedicalDocument>(
        `/documents/${documentId}/verify`,
        payload
      );
      return data;
    }

    await new Promise((r) => setTimeout(r, 350));
    mockDocumentsStore = mockDocumentsStore.map((doc) =>
      doc.id === documentId
        ? {
            ...doc,
            extractedMedications: payload.medications,
            extractedLabs: payload.labs,
            verificationStatus: payload.verificationStatus,
          }
        : doc
    );
    const updated = mockDocumentsStore.find((d) => d.id === documentId);
    if (!updated) throw new Error('Document not found.');
    return updated;
  },
};
