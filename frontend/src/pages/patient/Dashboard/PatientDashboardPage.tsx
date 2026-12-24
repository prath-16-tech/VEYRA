import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  CalendarClock,
  FileCheck2,
  FileText,
  Pill,
  ShieldAlert,
  Sparkles,
  UploadCloud,
} from 'lucide-react';
import { useAuth } from '../../../context/AuthContext';
import { documentService } from '../../../services/documentService';
import { prescriptionService } from '../../../services/prescriptionService';
import { safetyService } from '../../../services/safetyService';
import { summaryService } from '../../../services/summaryService';
import { doctorService } from '../../../services/doctorService';
import { USE_MOCK_API } from '../../../services/apiClient';
import type {
  AIHealthSummary,
  ConsultationNote,
  MedicalDocument,
  MedicineSafetyAlert,
  PrescriptionRecord,
} from '../../../types';
import { formatDate } from '../../../utils/formatters';
import { PageHeader } from '../../../components/common/PageHeader';
import { LoadingSpinner } from '../../../components/common/LoadingSpinner';
import { ErrorState } from '../../../components/common/ErrorState';
import { Card } from '../../../components/ui/Card';
import { Badge } from '../../../components/ui/Badge';
import { Button } from '../../../components/ui/Button';
import { MedicalIntelligenceScene } from '../../../components/three/MedicalIntelligenceScene';

export function PatientDashboardPage() {
  const { user } = useAuth();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [documents, setDocuments] = useState<MedicalDocument[]>([]);
  const [prescriptions, setPrescriptions] = useState<PrescriptionRecord[]>([]);
  const [recentConsultations, setRecentConsultations] = useState<ConsultationNote[]>([]);
  const [alerts, setAlerts] = useState<MedicineSafetyAlert[]>([]);
  const [summary, setSummary] = useState<AIHealthSummary | null>(null);
  const [nextFollowUp, setNextFollowUp] = useState<{ date: string; doctor: string } | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [docs, rxs, safety, sum, consultationList] = await Promise.all([
        documentService.listDocuments(),
        prescriptionService.listPatientPrescriptions(),
        safetyService.listSafetyAlerts(),
        summaryService.getHealthSummary(),
        doctorService.listPatientConsultations(),
      ]);
      setDocuments(docs);
      setPrescriptions(rxs);
      setRecentConsultations(consultationList);
      setAlerts(safety);
      setSummary(sum);
      const upcoming = consultationList.filter((item) => item.followUpDate && item.followUpDate >= new Date().toISOString().slice(0, 10)).sort((a, b) => String(a.followUpDate).localeCompare(String(b.followUpDate)))[0];
      if (upcoming?.followUpDate) setNextFollowUp({ date: upcoming.followUpDate, doctor: upcoming.doctorName });
      else setNextFollowUp(null);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to load dashboard.'
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, []);

  if (loading) return <LoadingSpinner label="Loading your health overview..." fullPage />;
  if (error) return <ErrorState message={error} onRetry={loadData} />;

  const pendingReviews = documents.filter(
    (d) => d.verificationStatus === 'PENDING_REVIEW'
  ).length;
  const activeRx = prescriptions.filter((p) => p.status === 'Active').length;
  const openAlerts = alerts.filter((a) => a.reviewStatus !== 'Resolved').length;

  return (
    <div className="space-y-7">
      <PageHeader
        eyebrow="PATIENT PORTAL"
        title={`Welcome back, ${user?.fullName.split(' ')[0] ?? 'Patient'}`}
        subtitle="Your verified records, active prescriptions, medicine safety notifications, and consent controls in one place."
        actions={
          <>
            <Link to="/patient/settings">
              <Button variant="outline" size="sm">
                Manage Consent
              </Button>
            </Link>
            <Link to="/patient/upload">
              <Button size="sm" leftIcon={<UploadCloud size={15} />}>
                Upload Document
              </Button>
            </Link>
          </>
        }
      />

      <MedicalIntelligenceScene compact label="Interactive connected care visualization" />

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card variant="elevated" className="flex items-center gap-4">
          <div className="w-12 h-12 rounded-2xl bg-[#E8F2FF] text-[#1559C5] flex items-center justify-center shrink-0">
            <FileCheck2 size={22} />
          </div>
          <div>
            <p className="text-xs font-semibold text-[#6B84A3]">Total Records</p>
            <p className="text-2xl font-bold text-[#07152E]">{documents.length}</p>
            <p className="text-[11px] text-[#2879E8]">
              {pendingReviews} pending OCR review
            </p>
          </div>
        </Card>

        <Card variant="elevated" className="flex items-center gap-4">
          <div className="w-12 h-12 rounded-2xl bg-[#E6F8FF] text-[#0284C7] flex items-center justify-center shrink-0">
            <Pill size={22} />
          </div>
          <div>
            <p className="text-xs font-semibold text-[#6B84A3]">Active Prescriptions</p>
            <p className="text-2xl font-bold text-[#07152E]">{activeRx}</p>
            <p className="text-[11px] text-[#5C718C]">
              {prescriptions.length} total logged
            </p>
          </div>
        </Card>

        <Card variant="elevated" className="flex items-center gap-4">
          <div className="w-12 h-12 rounded-2xl bg-amber-50 text-amber-600 flex items-center justify-center shrink-0">
            <ShieldAlert size={22} />
          </div>
          <div>
            <p className="text-xs font-semibold text-[#6B84A3]">Safety Alerts</p>
            <p className="text-2xl font-bold text-[#07152E]">{openAlerts}</p>
            <p className="text-[11px] text-amber-700">Evidence-backed checks</p>
          </div>
        </Card>

        <Card variant="navy" className="flex items-center gap-4">
          <div className="w-12 h-12 rounded-2xl bg-white/10 text-[#63C9F5] flex items-center justify-center shrink-0">
            <CalendarClock size={22} />
          </div>
            <div>
            <p className="text-xs font-semibold text-[#A8C4E6]">Next Follow-up</p>
              <p className="text-base font-bold text-white">{nextFollowUp ? formatDate(nextFollowUp.date) : 'No follow-up scheduled'}</p>
              <p className="text-[11px] text-[#63C9F5]">{nextFollowUp?.doctor ?? (USE_MOCK_API ? 'DEMO synthetic schedule' : 'Your clinician may add one')}</p>
          </div>
        </Card>
      </div>

      {/* Main Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Recent Documents */}
        <Card className="lg:col-span-7 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-[#07152E]">
              Recent Medical Documents
            </h2>
            <Link
              to="/patient/upload"
              className="text-xs font-semibold text-[#2879E8] hover:underline inline-flex items-center gap-1"
            >
              Upload / Review <ArrowRight size={13} />
            </Link>
          </div>

          <div className="divide-y divide-[#EDF3FA]">
            {documents.slice(0, 4).map((doc) => (
              <div
                key={doc.id}
                className="py-3.5 flex items-center justify-between gap-3"
              >
                <div className="flex items-center gap-3 min-w-0">
                  <div className="w-10 h-10 rounded-xl bg-[#EEF5FF] text-[#1559C5] flex items-center justify-center shrink-0">
                    <FileText size={18} />
                  </div>
                  <div className="min-w-0">
                    <p className="text-sm font-semibold text-[#07152E] truncate">
                      {doc.title}
                    </p>
                    <p className="text-xs text-[#6B84A3]">
                      {doc.documentType} • {formatDate(doc.documentDate)}
                    </p>
                  </div>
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
                    ? 'Needs Review'
                    : 'Rejected'}
                </Badge>
              </div>
            ))}
          </div>
        </Card>

        {/* AI Health Summary Preview */}
        <Card variant="ice" className="lg:col-span-5 flex flex-col justify-between space-y-4">
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 text-xs font-bold text-[#1559C5]">
                <Sparkles size={15} />
                AI HEALTH SUMMARY PREVIEW
              </span>
              <Badge tone="blue">EN / HI</Badge>
            </div>
            <p className="text-sm text-[#1E3A5F] leading-relaxed">
              {summary?.english.overview}
            </p>
          </div>

          <div className="pt-3 border-t border-[#D3E3F7] flex items-center justify-between">
            <span className="text-[11px] text-[#5C718C]">
              Linked to {summary?.citations.length ?? 0} verified records
            </span>
            <Link
              to="/patient/summary"
              className="text-xs font-bold text-[#1559C5] hover:underline inline-flex items-center gap-1"
            >
              Open Full Summary <ArrowRight size={13} />
            </Link>
          </div>
        </Card>

        {/* Recent Prescriptions */}
        <Card className="lg:col-span-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-[#07152E]">
              Recent Prescriptions
            </h2>
            <Link
              to="/patient/prescriptions"
              className="text-xs font-semibold text-[#2879E8] hover:underline inline-flex items-center gap-1"
            >
              View All <ArrowRight size={13} />
            </Link>
          </div>
          <div className="space-y-2.5">
            {prescriptions.slice(0, 3).map((rx) => (
              <div
                key={rx.id}
                className="p-3.5 rounded-xl bg-[#F7FAFF] border border-[#E1ECF8] flex items-center justify-between gap-3"
              >
                <div className="min-w-0">
                  <p className="text-sm font-bold text-[#07152E] truncate">
                    {rx.medicineName}{' '}
                    <span className="font-normal text-[#5C718C]">
                      ({rx.strength})
                    </span>
                  </p>
                  <p className="text-xs text-[#6B84A3]">
                    {rx.dosage} • {rx.frequency} • {rx.prescribingDoctor}
                  </p>
                </div>
                <Badge tone={rx.status === 'Active' ? 'blue' : 'slate'}>
                  {rx.status}
                </Badge>
              </div>
            ))}
          </div>
        </Card>

        {/* Safety Notifications */}
        <Card className="lg:col-span-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-[#07152E]">
              Medicine Safety Notifications
            </h2>
            <Link
              to="/patient/safety"
              className="text-xs font-semibold text-[#2879E8] hover:underline inline-flex items-center gap-1"
            >
              Safety Center <ArrowRight size={13} />
            </Link>
          </div>
          <div className="space-y-2.5">
            {alerts.slice(0, 3).map((al) => (
              <div
                key={al.id}
                className="p-3.5 rounded-xl bg-[#F7FAFF] border border-[#E1ECF8] flex items-start justify-between gap-3"
              >
                <div className="min-w-0">
                  <p className="text-sm font-bold text-[#07152E]">{al.title}</p>
                  <p className="text-xs text-[#5C718C] mt-0.5 line-clamp-2">
                    {al.reason}
                  </p>
                </div>
                <Badge
                  tone={
                    al.severity === 'HIGH'
                      ? 'red'
                      : al.severity === 'MODERATE'
                      ? 'amber'
                      : 'blue'
                  }
                >
                  {al.severity}
                </Badge>
              </div>
            ))}
          </div>
        </Card>
      </div>

      {/* Quick Timeline Shortcut */}
      <Card variant="default" className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3.5">
          <div className="w-11 h-11 rounded-xl bg-[#EAF2FF] text-[#1559C5] flex items-center justify-center">
            <Activity size={20} />
          </div>
          <div>
            <h3 className="text-sm font-bold text-[#07152E]">
              Explore Your Chronological Medical Timeline
            </h3>
            <p className="text-xs text-[#5C718C]">
              Every verified prescription, lab report, and consultation in sequence.
            </p>
          </div>
        </div>
        <Link to="/patient/timeline">
          <Button variant="outline" size="sm" rightIcon={<ArrowRight size={14} />}>
            Open Timeline
          </Button>
        </Link>
      </Card>

      {recentConsultations.length > 0 && (
        <Card className="space-y-4">
          <h2 className="text-base font-bold text-[#07152E]">Recent Consultations</h2>
          <div className="space-y-3">
            {recentConsultations.slice(0, 3).map((consultation) => (
              <div key={consultation.id} className="p-3.5 rounded-xl bg-[#F7FAFF] border border-[#E1ECF8]">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-bold text-[#07152E]">{consultation.chiefComplaint}</p>
                  <span className="text-xs text-[#6B84A3]">{formatDate(consultation.date)}</span>
                </div>
                <p className="text-xs text-[#2879E8] mt-1">{consultation.doctorName}</p>
                <p className="text-sm text-[#4A6280] mt-2">{consultation.notes}</p>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
