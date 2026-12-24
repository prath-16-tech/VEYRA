import { apiClient, USE_MOCK_API } from './apiClient';
import type {
  DocumentType,
  MedicalDocument,
  OCRExtractedLab,
  OCRExtractedMedication,
  OCRPatientDetails,
  VerificationStatus,
} from '../types';
import { currentDemoUserId, readDemoValue, saveDemoFile, writeDemoValue } from './demoStore';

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

function getDemoDocuments(): MedicalDocument[] {
  const userId = currentDemoUserId() ?? 'pat_01';
  return readDemoValue(`documents:${userId}`, userId === 'pat_01' ? [...INITIAL_DOCUMENTS] : []);
}

function backendDocumentType(value: DocumentType): string {
  if (value === 'Lab report') return 'lab_report';
  if (value === 'Prescription') return 'prescription';
  return 'other';
}

function mapPatientDetails(fields: any): OCRPatientDetails | undefined {
  const patient = fields?.patient_details ?? fields?.patientDetails;
  if (!patient) return undefined;
  const read = (field: any): string => typeof field === 'string' ? field : field?.name ?? '';
  const details: OCRPatientDetails = {
    name: read(patient.name),
    patientId: read(patient.patient_id ?? patient.patientId),
    age: read(patient.age),
    gender: read(patient.gender),
  };
  return Object.values(details).some(Boolean) ? details : undefined;
}

async function mapBackendDocument(raw: any): Promise<MedicalDocument> {
  let extraction: any = null;
  try { extraction = (await apiClient.get(`/ocr/${raw.id}`)).data; }
  catch (error: any) { if (error?.response?.status !== 404) throw error; }
  const fields = { ...(extraction?.structured_fields ?? {}), ...(extraction?.patient_corrected_fields ?? {}) };
  const meds = Array.isArray(fields.medications) ? fields.medications : [];
  const labs = Array.isArray(fields.labs) ? fields.labs : [];
  const parserFlags = Array.isArray(extraction?.structured_fields?.flags)
    ? extraction.structured_fields.flags.filter((flag: unknown): flag is string => typeof flag === 'string')
    : [];
  const extractionState = String(extraction?.status ?? 'not-run');
  const engine = extraction?.ocr_engine_version ? ` via ${extraction.ocr_engine_version}` : '';
  const ocrSummary = extraction?.error_message ?? (
    extraction
      ? extractionState === 'verified'
        ? `OCR extraction completed${engine}; this document has already been human verified.`
        : extractionState === 'failed'
          ? `OCR failed${engine}. Check the original document and try another scan.`
          : `OCR ${extractionState}${engine}; review the extracted fields before confirming.`
      : 'OCR has not been run.'
  );
  return {
    id: raw.id, title: raw.original_filename.replace(/\.[^/.]+$/, ''),
    documentType: raw.document_type === 'lab_report' ? 'Lab report' : raw.document_type === 'prescription' ? 'Prescription' : 'Other',
    documentDate: raw.created_at.slice(0, 10), uploadedAt: raw.created_at, fileName: raw.original_filename,
    fileSizeKb: Math.round(raw.file_size_bytes / 1024), mimeType: raw.mime_type,
    verificationStatus: raw.status === 'verified' ? 'VERIFIED' : fields._decision === 'rejected' ? 'REJECTED' : 'PENDING_REVIEW',
    ocrSummary,
    extractedMedications: meds.map((m: any) => ({ ...m, id: String(m.id), medicineName: m.medicineName ?? '', strength: m.strength ?? '', dosage: m.dosage ?? '', frequency: m.frequency ?? '', duration: m.duration ?? '', confidence: m.confidence ?? 0, status: m.status ?? 'pending' })),
    extractedLabs: labs.map((l: any) => ({ ...l, id: String(l.id), testName: l.testName ?? '', result: l.result ?? '', units: l.units ?? '', confidence: l.confidence ?? 0, status: l.status ?? 'pending' })),
    patientDetails: mapPatientDetails(fields),
    rawText: extraction?.raw_text ?? undefined,
    extractionProvenance: extraction?.ocr_engine_version ?? undefined,
    parserFlags,
    confidenceScore: extraction?.confidence_score ?? undefined,
  };
}

export const documentService = {
  async listDocuments(): Promise<MedicalDocument[]> {
    if (!USE_MOCK_API) {
      const { data } = await apiClient.get<any[]>('/documents');
      return Promise.all(data.map(mapBackendDocument));
    }
    await new Promise((r) => setTimeout(r, 300));
    return [...getDemoDocuments()];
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
      formData.append('document_type', backendDocumentType(params.documentType));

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
      await apiClient.post(`/ocr/${data.id}/process`);
      return mapBackendDocument(data);
    }

    params.onProgress?.(10);
    const form = new FormData();
    form.append('file', params.file);
    form.append('document_type', backendDocumentType(params.documentType));
    let ocrResponse: any;
    try {
      const ocrBase = import.meta.env.VITE_OCR_API_BASE_URL || 'http://localhost:8001';
      const response = await fetch(`${ocrBase}/extract`, { method: 'POST', body: form });
      ocrResponse = await response.json();
      if (!response.ok || ocrResponse.extraction_status !== 'completed') {
        throw new Error(ocrResponse.extracted_text || ocrResponse.detail || 'PaddleOCR could not read this document.');
      }
    } catch (error) {
      throw new Error(`Genuine PaddleOCR failed: ${error instanceof Error ? error.message : 'OCR service unavailable.'}`);
    }
    params.onProgress?.(75);
    const structured = ocrResponse.structured_fields ?? ocrResponse.structured_data ?? {};
    const newDoc: MedicalDocument = {
      id: `doc_${Date.now()}`,
      title: params.title?.trim() || params.file.name.replace(/\.[^/.]+$/, ''),
      documentType: params.documentType,
      documentDate: params.documentDate,
      uploadedAt: new Date().toISOString(),
      fileName: params.file.name,
      fileSizeKb: Math.max(12, Math.round(params.file.size / 1024)),
      mimeType: params.file.type || 'application/pdf',
      verificationStatus: 'PENDING_REVIEW',
      ocrSummary: `${ocrResponse.engine_version ?? ocrResponse.engine ?? 'PaddleOCR'} processed the uploaded file. Review all uncertain fields before confirmation.`,
      rawText: ocrResponse.raw_text ?? ocrResponse.extracted_text ?? '',
      extractionProvenance: 'paddleocr',
      extractedMedications: (structured.medications ?? []).map((m: any) => ({ ...m, id: String(m.id), medicineName: m.medicineName ?? '', strength: m.strength ?? '', dosage: m.dosage ?? '', frequency: m.frequency ?? '', duration: m.duration ?? '', confidence: Number(m.confidence ?? 0), status: 'pending' as const })),
      extractedLabs: (structured.labs ?? []).map((l: any) => ({ ...l, id: String(l.id), testName: l.testName ?? '', result: l.result ?? '', units: l.units ?? '', confidence: Number(l.confidence ?? 0), status: 'pending' as const })),
      patientDetails: mapPatientDetails(structured),
    };
    await saveDemoFile(newDoc.id, params.file);
    params.onProgress?.(95);
    writeDemoValue(`documents:${currentDemoUserId() ?? 'pat_01'}`, [newDoc, ...getDemoDocuments()]);
    params.onProgress?.(100);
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
      const corrected = { medications: payload.medications, labs: payload.labs,
        _decision: payload.verificationStatus === 'REJECTED' ? 'rejected' : 'confirmed' };
      if (payload.verificationStatus === 'REJECTED') {
        await apiClient.put(`/ocr/${documentId}/review`, { corrected_fields: corrected });
      } else {
        await apiClient.put(`/ocr/${documentId}/review`, { corrected_fields: corrected });
        await apiClient.post(`/ocr/${documentId}/verify`, {
          title: documentId, record_type: payload.labs.length ? 'lab_report' : 'prescription', final_clinical_data: corrected,
        });
      }
      const { data } = await apiClient.get(`/documents/${documentId}`);
      return mapBackendDocument(data);
    }

    await new Promise((r) => setTimeout(r, 350));
    const mockDocumentsStore = getDemoDocuments().map((doc) =>
      doc.id === documentId
        ? {
            ...doc,
            extractedMedications: payload.medications,
            extractedLabs: payload.labs,
            verificationStatus: payload.verificationStatus,
          }
        : doc
    );
    writeDemoValue(`documents:${currentDemoUserId() ?? 'pat_01'}`, mockDocumentsStore);
    const updated = mockDocumentsStore.find((d) => d.id === documentId);
    if (!updated) throw new Error('Document not found.');
    return updated;
  },
};
