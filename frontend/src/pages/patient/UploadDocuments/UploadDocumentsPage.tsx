import { useEffect, useState, type FormEvent } from 'react';
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Edit3,
  FileText,
  ScanLine,
  UploadCloud,
  X,
} from 'lucide-react';
import { documentService } from '../../../services/documentService';
import type {
  DocumentType,
  MedicalDocument,
  OCRExtractedLab,
  OCRExtractedMedication,
} from '../../../types';
import { formatDate, formatFileSize } from '../../../utils/formatters';
import { PageHeader } from '../../../components/common/PageHeader';
import { LoadingSpinner } from '../../../components/common/LoadingSpinner';
import { ErrorState } from '../../../components/common/ErrorState';
import { Card } from '../../../components/ui/Card';
import { Badge } from '../../../components/ui/Badge';
import { Button } from '../../../components/ui/Button';
import { Input } from '../../../components/ui/Input';
import { FileUpload } from '../../../components/ui/FileUpload';
import { InsightExperiencePanel } from '../../../components/experience/InsightExperiencePanel';
import { manualRecordService } from '../../../services/manualRecordService';

const DOC_TYPES: DocumentType[] = [
  'Prescription',
  'Lab report',
  'Medical report',
  'Discharge summary',
  'Other',
];

export function UploadDocumentsPage() {
  const [documents, setDocuments] = useState<MedicalDocument[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Upload state
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [docType, setDocType] = useState<DocumentType>('Prescription');
  const [docDate, setDocDate] = useState(() =>
    new Date().toISOString().slice(0, 10)
  );
  const [docTitle, setDocTitle] = useState('');
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadSuccess, setUploadSuccess] = useState<string | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);

  // Active OCR Review state
  const [activeDocId, setActiveDocId] = useState<string | null>(null);
  const [medDrafts, setMedDrafts] = useState<OCRExtractedMedication[]>([]);
  const [labDrafts, setLabDrafts] = useState<OCRExtractedLab[]>([]);
  const [editingMedId, setEditingMedId] = useState<string | null>(null);
  const [editingLabId, setEditingLabId] = useState<string | null>(null);
  const [isSavingReview, setIsSavingReview] = useState(false);
  const [reviewError, setReviewError] = useState<string | null>(null);
  const [manualTitle, setManualTitle] = useState('');
  const [manualDetails, setManualDetails] = useState('');
  const [manualNotice, setManualNotice] = useState('');
  const [manualSaving, setManualSaving] = useState(false);

  const loadDocuments = async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await documentService.listDocuments();
      setDocuments(list);
      const pending = list.find((d) => d.verificationStatus === 'PENDING_REVIEW');
      const target = pending ?? list[0] ?? null;
      if (target) {
        selectDocumentForReview(target);
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to load documents.'
      );
    } finally {
      setLoading(false);
    }
  };

  const selectDocumentForReview = (doc: MedicalDocument) => {
    setActiveDocId(doc.id);
    setMedDrafts(doc.extractedMedications.map((m) => ({ ...m })));
    setLabDrafts(doc.extractedLabs.map((l) => ({ ...l })));
    setEditingMedId(null);
    setEditingLabId(null);
  };

  useEffect(() => {
    void loadDocuments();
  }, []);

  const handleUpload = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      setUploadError('Please select or capture a file first.');
      return;
    }

    setIsUploading(true);
    setUploadError(null);
    setUploadSuccess(null);
    setUploadProgress(0);

    try {
      const created = await documentService.uploadDocument({
        file: selectedFile,
        documentType: docType,
        documentDate: docDate,
        title: docTitle,
        onProgress: setUploadProgress,
      });

      setDocuments((prev) => [created, ...prev]);
      selectDocumentForReview(created);
      setSelectedFile(null);
      setDocTitle('');
      setUploadSuccess(
        `Uploaded "${created.title}". OCR output is pending—please verify below.`
      );
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : 'Upload failed.');
    } finally {
      setIsUploading(false);
    }
  };

  const activeDoc = documents.find((d) => d.id === activeDocId) ?? null;

  const updateMedStatus = (
    id: string,
    status: OCRExtractedMedication['status']
  ) => {
    setMedDrafts((prev) =>
      prev.map((m) => (m.id === id ? { ...m, status, uncertain: false } : m))
    );
  };

  const updateMedField = (
    id: string,
    field: keyof OCRExtractedMedication,
    value: string
  ) => {
    setMedDrafts((prev) =>
      prev.map((m) =>
        m.id === id ? { ...m, [field]: value, status: 'edited', uncertain: false } : m
      )
    );
  };

  const updateLabStatus = (id: string, status: OCRExtractedLab['status']) => {
    setLabDrafts((prev) =>
      prev.map((l) => (l.id === id ? { ...l, status, uncertain: false } : l))
    );
  };

  const updateLabField = (
    id: string,
    field: keyof OCRExtractedLab,
    value: string
  ) => {
    setLabDrafts((prev) =>
      prev.map((l) =>
        l.id === id ? { ...l, [field]: value, status: 'edited', uncertain: false } : l
      )
    );
  };

  const handleFinalizeVerification = async (
    decision: 'VERIFIED' | 'REJECTED'
  ) => {
    if (!activeDoc) return;
    setReviewError(null);
    if (decision === 'VERIFIED' && [...medDrafts, ...labDrafts].some((item) => item.status === 'pending')) {
      setReviewError('Confirm, edit, or reject every extracted field before saving the verified record.');
      return;
    }
    setIsSavingReview(true);
    try {
      const updated = await documentService.verifyDocumentOcr(activeDoc.id, {
        medications: medDrafts,
        labs: labDrafts,
        verificationStatus: decision,
      });
      setDocuments((prev) =>
        prev.map((d) => (d.id === updated.id ? updated : d))
      );
      selectDocumentForReview(updated);
    } catch (err) {
      setReviewError(err instanceof Error ? err.message : 'Unable to save your review.');
    } finally {
      setIsSavingReview(false);
    }
  };

  if (loading) return <LoadingSpinner label="Loading documents & OCR queue..." fullPage />;
  if (error) return <ErrorState message={error} onRetry={loadDocuments} />;

  return (
    <div className="space-y-7">
      <PageHeader
        eyebrow="DOCUMENT INTAKE & HUMAN OCR REVIEW"
        title="Upload & Verify Medical Records"
        subtitle="Upload PDFs or images, then confirm, edit, or reject OCR extractions. Records remain pending until a human verifies them."
      />

      <InsightExperiencePanel kind="documents" />

      <Card className="space-y-4">
        <div><h2 className="text-base font-bold text-[#07152E]">Add a Medical History Entry</h2><p className="text-xs text-[#6B84A3]">Patient-entered information is attributed to you and is not presented as clinician-validated.</p></div>
        <form className="grid grid-cols-1 md:grid-cols-3 gap-3" onSubmit={async (event) => {
          event.preventDefault(); setManualSaving(true); setManualNotice('');
          try { await manualRecordService.create({ record_type: 'patient_note', title: manualTitle.trim(), summary: manualDetails.trim(), clinical_data: { patient_note: manualDetails.trim() }, record_date: new Date().toISOString() }); setManualNotice('Patient-entered record saved. This is not clinical validation.'); setManualTitle(''); setManualDetails(''); }
          catch (err) { setManualNotice(err instanceof Error ? err.message : 'Unable to save this entry.'); }
          finally { setManualSaving(false); }
        }}>
          <Input label="Entry title" value={manualTitle} onChange={(e) => setManualTitle(e.target.value)} required minLength={2} placeholder="e.g. Seasonal allergy history" />
          <div className="md:col-span-2"><label className="block text-xs font-semibold uppercase tracking-wider text-[#334E6F] mb-1.5">Details</label><textarea className="w-full min-h-11 p-3 rounded-xl border border-[#D3E1F2] bg-white text-sm" value={manualDetails} onChange={(e) => setManualDetails(e.target.value)} required minLength={2} /></div>
          <div className="md:col-span-3 flex items-center gap-3"><Button type="submit" isLoading={manualSaving}>Save Patient-Entered Record</Button>{manualNotice && <span role="status" className="text-xs text-[#1559C5]">{manualNotice}</span>}</div>
        </form>
      </Card>

      {reviewError && <Card className="border-red-200 bg-red-50 text-sm text-red-800" role="alert">{reviewError}</Card>}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Upload Form */}
        <Card className="lg:col-span-5 space-y-5">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-[#E8F2FF] text-[#1559C5] flex items-center justify-center">
              <UploadCloud size={18} />
            </div>
            <div>
              <h2 className="text-base font-bold text-[#07152E]">
                Upload New Document
              </h2>
              <p className="text-xs text-[#6B84A3]">
                PDF, photo, or mobile camera capture
              </p>
            </div>
          </div>

          <form onSubmit={handleUpload} className="space-y-4">
            <FileUpload
              selectedFile={selectedFile}
              onFileSelect={(file) => {
                setSelectedFile(file);
                setUploadError(null);
                setUploadSuccess(null);
              }}
            />

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-[#334E6F] mb-1.5">
                Document Type
              </label>
              <select
                value={docType}
                onChange={(e) => setDocType(e.target.value as DocumentType)}
                className="w-full h-11 px-3.5 rounded-xl border border-[#D3E1F2] bg-white text-sm text-[#0F2544] focus:outline-none focus:ring-2 focus:ring-[#2879E8]/25 focus:border-[#2879E8]"
              >
                {DOC_TYPES.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <Input
                label="Document Date"
                type="date"
                value={docDate}
                onChange={(e) => setDocDate(e.target.value)}
                required
              />
              <Input
                label="Title (Optional)"
                placeholder="e.g. Cardiology Rx"
                value={docTitle}
                onChange={(e) => setDocTitle(e.target.value)}
              />
            </div>

            {isUploading && (
              <div className="space-y-1.5">
                <div className="flex justify-between text-xs font-semibold text-[#1559C5]">
                  <span>Uploading &amp; running OCR...</span>
                  <span>{uploadProgress}%</span>
                </div>
                <div className="h-2 rounded-full bg-[#E5EFFC] overflow-hidden">
                  <div
                    className="h-full bg-[#2879E8] transition-all duration-200"
                    style={{ width: `${uploadProgress}%` }}
                  />
                </div>
              </div>
            )}

            {uploadError && (
              <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700">
                {uploadError}
              </div>
            )}

            {uploadSuccess && (
              <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 flex items-start gap-2">
                <CheckCircle2 size={15} className="shrink-0 mt-0.5" />
                <span>{uploadSuccess}</span>
              </div>
            )}

            <Button
              type="submit"
              className="w-full"
              isLoading={isUploading}
              leftIcon={<UploadCloud size={16} />}
            >
              Upload &amp; Extract
            </Button>
          </form>

          {/* Document Queue List */}
          <div className="pt-4 border-t border-[#E6EFFA] space-y-2.5">
            <p className="text-xs font-bold uppercase tracking-wider text-[#6B84A3]">
              Uploaded Documents ({documents.length})
            </p>
            <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
              {documents.map((doc) => (
                <button
                  key={doc.id}
                  type="button"
                  onClick={() => selectDocumentForReview(doc)}
                  className={`w-full text-left p-3 rounded-xl border transition-all flex items-center justify-between gap-2 cursor-pointer ${
                    activeDocId === doc.id
                      ? 'bg-[#EEF5FF] border-[#2879E8]'
                      : 'bg-white border-[#E1ECF8] hover:border-[#A7C5EA]'
                  }`}
                >
                  <div className="min-w-0">
                    <p className="text-xs font-bold text-[#07152E] truncate">
                      {doc.title}
                    </p>
                    <p className="text-[11px] text-[#6B84A3]">
                      {doc.documentType} • {formatDate(doc.documentDate)} •{' '}
                      {formatFileSize(doc.fileSizeKb)}
                    </p>
                  </div>
                  <Badge
                    tone={
                      doc.verificationStatus === 'VERIFIED'
                        ? 'green'
                        : doc.verificationStatus === 'PENDING_REVIEW'
                        ? 'amber'
                        : 'red'
                    }
                  >
                    {doc.verificationStatus === 'VERIFIED'
                      ? 'Verified'
                      : doc.verificationStatus === 'PENDING_REVIEW'
                      ? 'Pending'
                      : 'Rejected'}
                  </Badge>
                </button>
              ))}
            </div>
          </div>
        </Card>

        {/* OCR Verification Workspace */}
        <Card className="lg:col-span-7 space-y-5">
          {!activeDoc ? (
            <p className="text-sm text-[#5C718C]">
              Select a document to review extracted fields.
            </p>
          ) : (
            <>
              <div className="flex flex-wrap items-start justify-between gap-3 pb-4 border-b border-[#E6EFFA]">
                <div className="flex items-start gap-3">
                  <div className="w-10 h-10 rounded-xl bg-[#07152E] text-[#63C9F5] flex items-center justify-center shrink-0">
                    <ScanLine size={19} />
                  </div>
                  <div>
                    <h2 className="text-base font-bold text-[#07152E]">
                      OCR Verification: {activeDoc.title}
                    </h2>
                    <p className="text-xs text-[#6B84A3]">
                      {activeDoc.fileName} • {activeDoc.documentType} •{' '}
                      {formatDate(activeDoc.documentDate)}
                    </p>
                  </div>
                </div>
                <Badge
                  tone={
                    activeDoc.verificationStatus === 'VERIFIED'
                      ? 'green'
                      : activeDoc.verificationStatus === 'PENDING_REVIEW'
                      ? 'amber'
                      : 'red'
                  }
                >
                  {activeDoc.verificationStatus === 'VERIFIED'
                    ? 'Human Verified'
                    : activeDoc.verificationStatus === 'PENDING_REVIEW'
                    ? 'Pending Human Verification'
                    : 'Rejected'}
                </Badge>
              </div>

              {activeDoc.previewUrl && (
                <div className="rounded-xl overflow-hidden border border-[#DCE7F5] bg-[#F8FBFF] max-h-52 flex items-center justify-center">
                  <img
                    src={activeDoc.previewUrl}
                    alt={activeDoc.title}
                    className="max-h-52 object-contain"
                  />
                </div>
              )}

              {activeDoc.ocrSummary && (
                <div className="p-3.5 rounded-xl bg-[#F4F8FF] border border-[#DCE7F5] text-xs text-[#2B486F] flex items-start gap-2">
                  <FileText size={15} className="text-[#2879E8] shrink-0 mt-0.5" />
                  <span>{activeDoc.ocrSummary}</span>
                </div>
              )}

              {activeDoc.parserFlags && activeDoc.parserFlags.length > 0 && (
                <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900 space-y-1" role="status">
                  <p className="font-bold">OCR parser notes</p>
                  <ul className="list-disc pl-4 space-y-1">
                    {activeDoc.parserFlags.map((flag, index) => <li key={`${index}-${flag}`}>{flag}</li>)}
                  </ul>
                </div>
              )}

              {activeDoc.rawText?.trim() && (
                <div className="rounded-xl border border-[#DCE7F5] bg-white p-4 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-xs font-bold uppercase tracking-wider text-[#334E6F]">Extracted text from document</h3>
                    <div className="flex items-center gap-2 text-[11px] text-[#6B84A3]">
                      {activeDoc.extractionProvenance && <span>{activeDoc.extractionProvenance}</span>}
                      {typeof activeDoc.confidenceScore === 'number' && <span>{Math.round(activeDoc.confidenceScore * 100)}% overall confidence</span>}
                    </div>
                  </div>
                  <pre className="max-h-64 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-[#F8FBFF] border border-[#E6EFFA] p-3 text-xs leading-5 text-[#203A5D] font-sans">{activeDoc.rawText}</pre>
                  <p className="text-[11px] text-[#6B84A3]">Compare every extracted value with the original document. OCR text is not a clinical validation.</p>
                </div>
              )}

              {medDrafts.length === 0 && labDrafts.length === 0 && activeDoc.rawText?.trim() && (
                <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900" role="status">
                  The document text was read, but no structured medication or lab fields were identified. The original OCR text is shown above; do not treat this as a verified medication or lab list.
                </div>
              )}

              {activeDoc.patientDetails && (
                <div className="p-4 rounded-2xl border border-[#DCE7F5] bg-[#F8FBFF] space-y-3">
                  <div>
                    <h3 className="text-xs font-bold uppercase tracking-wider text-[#334E6F]">
                      Patient Details Detected in Document
                    </h3>
                    <p className="text-xs text-[#6B84A3] mt-1">
                      Extracted from the uploaded document. Compare with the source before verification; these details do not change your VEYRA profile.
                    </p>
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                    <div><span className="block text-[#6B84A3]">Patient Name</span><strong className="text-[#0F2544]">{activeDoc.patientDetails.name || '—'}</strong></div>
                    <div><span className="block text-[#6B84A3]">Patient ID</span><strong className="text-[#0F2544]">{activeDoc.patientDetails.patientId || '—'}</strong></div>
                    <div><span className="block text-[#6B84A3]">Age</span><strong className="text-[#0F2544]">{activeDoc.patientDetails.age || '—'}</strong></div>
                    <div><span className="block text-[#6B84A3]">Gender</span><strong className="text-[#0F2544]">{activeDoc.patientDetails.gender || '—'}</strong></div>
                  </div>
                </div>
              )}

              {/* Medications */}
              {medDrafts.length > 0 && (
                <div className="space-y-3">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-[#334E6F]">
                    Extracted Medications ({medDrafts.length})
                  </h3>
                  {medDrafts.map((med) => {
                    const isEditing = editingMedId === med.id;
                    return (
                      <div
                        key={med.id}
                        className={`p-4 rounded-2xl border space-y-3 ${
                          med.uncertain
                            ? 'bg-amber-50/70 border-amber-300'
                            : 'bg-[#F8FBFF] border-[#DCE7F5]'
                        }`}
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <span className="text-sm font-bold text-[#07152E]">
                              {med.medicineName}
                            </span>
                            <Badge
                              tone={
                                med.confidence >= 0.85 ? 'blue' : 'amber'
                              }
                            >
                              {med.confidence ? `${Math.round(med.confidence * 100)}% confidence` : 'Read from PDF'}
                            </Badge>
                            {med.uncertain && (
                              <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-amber-800">
                                <AlertTriangle size={13} />
                                Uncertain field
                              </span>
                            )}
                          </div>
                          <Badge
                            tone={
                              med.status === 'confirmed' || med.status === 'edited'
                                ? 'green'
                                : med.status === 'rejected'
                                ? 'red'
                                : 'slate'
                            }
                          >
                            {med.status}
                          </Badge>
                        </div>

                        {isEditing ? (
                          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                            <Input
                              label="Medicine Name"
                              value={med.medicineName}
                              onChange={(e) =>
                                updateMedField(
                                  med.id,
                                  'medicineName',
                                  e.target.value
                                )
                              }
                            />
                            <Input
                              label="Strength"
                              value={med.strength}
                              onChange={(e) =>
                                updateMedField(
                                  med.id,
                                  'strength',
                                  e.target.value
                                )
                              }
                            />
                            <Input
                              label="Dosage"
                              value={med.dosage}
                              onChange={(e) =>
                                updateMedField(med.id, 'dosage', e.target.value)
                              }
                            />
                            <Input
                              label="Frequency"
                              value={med.frequency}
                              onChange={(e) =>
                                updateMedField(
                                  med.id,
                                  'frequency',
                                  e.target.value
                                )
                              }
                            />
                            <Input
                              label="Duration"
                              value={med.duration}
                              onChange={(e) =>
                                updateMedField(
                                  med.id,
                                  'duration',
                                  e.target.value
                                )
                              }
                            />
                          </div>
                        ) : (
                          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                            <div>
                              <span className="text-[#6B84A3] block">Strength</span>
                              <strong className="text-[#0F2544]">
                                {med.strength}
                              </strong>
                            </div>
                            <div>
                              <span className="text-[#6B84A3] block">Dosage</span>
                              <strong className="text-[#0F2544]">
                                {med.dosage}
                              </strong>
                            </div>
                            <div>
                              <span className="text-[#6B84A3] block">Frequency</span>
                              <strong className="text-[#0F2544]">
                                {med.frequency}
                              </strong>
                            </div>
                            <div>
                              <span className="text-[#6B84A3] block">Duration</span>
                              <strong className="text-[#0F2544]">
                                {med.duration}
                              </strong>
                            </div>
                          </div>
                        )}

                        <div className="flex flex-wrap items-center gap-2 pt-1">
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            onClick={() => updateMedStatus(med.id, 'confirmed')}
                            leftIcon={<Check size={13} />}
                          >
                            Confirm
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            onClick={() =>
                              setEditingMedId(isEditing ? null : med.id)
                            }
                            leftIcon={<Edit3 size={13} />}
                          >
                            {isEditing ? 'Done Editing' : 'Edit'}
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            onClick={() => updateMedStatus(med.id, 'rejected')}
                            leftIcon={<X size={13} />}
                          >
                            Reject
                          </Button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}

              {/* Lab Results */}
              {labDrafts.length > 0 && (
                <div className="space-y-3">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-[#334E6F]">
                    Extracted Lab Results ({labDrafts.length})
                  </h3>
                  {labDrafts.map((lab) => {
                    const isEditing = editingLabId === lab.id;
                    return (
                      <div
                        key={lab.id}
                        className={`p-4 rounded-2xl border space-y-3 ${
                          lab.uncertain
                            ? 'bg-amber-50/70 border-amber-300'
                            : 'bg-[#F8FBFF] border-[#DCE7F5]'
                        }`}
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <span className="text-sm font-bold text-[#07152E]">
                              {lab.testName}
                            </span>
                            <Badge
                              tone={
                                lab.confidence >= 0.85 ? 'blue' : 'amber'
                              }
                            >
                              {Math.round(lab.confidence * 100)}% confidence
                            </Badge>
                          </div>
                          <Badge
                            tone={
                              lab.status === 'confirmed' || lab.status === 'edited'
                                ? 'green'
                                : lab.status === 'rejected'
                                ? 'red'
                                : 'slate'
                            }
                          >
                            {lab.status}
                          </Badge>
                        </div>

                        {isEditing ? (
                          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                            <Input
                              label="Test Name"
                              value={lab.testName}
                              onChange={(e) =>
                                updateLabField(
                                  lab.id,
                                  'testName',
                                  e.target.value
                                )
                              }
                            />
                            <Input
                              label="Result"
                              value={lab.result}
                              onChange={(e) =>
                                updateLabField(lab.id, 'result', e.target.value)
                              }
                            />
                            <Input
                              label="Units"
                              value={lab.units}
                              onChange={(e) =>
                                updateLabField(lab.id, 'units', e.target.value)
                              }
                            />
                          </div>
                        ) : (
                          <div className="grid grid-cols-3 gap-2 text-xs">
                            <div>
                              <span className="text-[#6B84A3] block">Result</span>
                              <strong className="text-[#0F2544]">
                                {lab.result}
                              </strong>
                            </div>
                            <div>
                              <span className="text-[#6B84A3] block">Units</span>
                              <strong className="text-[#0F2544]">
                                {lab.units}
                              </strong>
                            </div>
                            <div>
                              <span className="text-[#6B84A3] block">
                                Reference
                              </span>
                              <strong className="text-[#0F2544]">
                                {lab.referenceRange ?? '—'}
                              </strong>
                            </div>
                          </div>
                        )}

                        <div className="flex flex-wrap items-center gap-2 pt-1">
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            onClick={() => updateLabStatus(lab.id, 'confirmed')}
                            leftIcon={<Check size={13} />}
                          >
                            Confirm
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            onClick={() =>
                              setEditingLabId(isEditing ? null : lab.id)
                            }
                            leftIcon={<Edit3 size={13} />}
                          >
                            {isEditing ? 'Done Editing' : 'Edit'}
                          </Button>
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            onClick={() => updateLabStatus(lab.id, 'rejected')}
                            leftIcon={<X size={13} />}
                          >
                            Reject
                          </Button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}

              {/* Finalize Actions */}
              <div className="pt-4 border-t border-[#E6EFFA] flex flex-wrap items-center justify-between gap-3">
                <p className="text-xs text-[#6B84A3]">
                  Human verification required before inclusion in your verified health summary.
                </p>
                <div className="flex items-center gap-2.5">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    isLoading={isSavingReview}
                    onClick={() => void handleFinalizeVerification('REJECTED')}
                  >
                    Reject Document
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    isLoading={isSavingReview}
                    onClick={() => void handleFinalizeVerification('VERIFIED')}
                    leftIcon={<CheckCircle2 size={15} />}
                  >
                    Confirm &amp; Verify Record
                  </Button>
                </div>
              </div>
            </>
          )}
        </Card>
      </div>
    </div>
  );
}
