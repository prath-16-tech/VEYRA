import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Activity,
  FileText,
  FlaskConical,
  Pill,
  ShieldAlert,
} from 'lucide-react';
import { doctorService } from '../../../services/doctorService';
import type { ConsentedPatient, PatientRecordBundle } from '../../../types';
import { formatDate } from '../../../utils/formatters';
import { PageHeader } from '../../../components/common/PageHeader';
import { DoctorExperiencePanel } from '../../../components/experience/DoctorExperiencePanel';
import { LoadingSpinner } from '../../../components/common/LoadingSpinner';
import { ErrorState } from '../../../components/common/ErrorState';
import { Card } from '../../../components/ui/Card';
import { Badge } from '../../../components/ui/Badge';

export function DoctorPatientRecordsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [patients, setPatients] = useState<ConsentedPatient[]>([]);
  const [selectedId, setSelectedId] = useState<string>(
    searchParams.get('patient') ?? ''
  );
  const [bundle, setBundle] = useState<PatientRecordBundle | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const init = async () => {
      setLoading(true);
      setError(null);
      try {
        const list = await doctorService.listConsentedPatients();
        setPatients(list);
        const targetId = searchParams.get('patient') || list[0]?.id || '';
        setSelectedId(targetId);
        if (targetId) {
          const rec = await doctorService.getPatientRecords(targetId);
          setBundle(rec);
        }
      } catch (err) {
        setError(
          err instanceof Error ? err.message : 'Unable to load patient records.'
        );
      } finally {
        setLoading(false);
      }
    };
    void init();
  }, [searchParams]);

  const handleSelectPatient = async (id: string) => {
    setSelectedId(id);
    setSearchParams({ patient: id });
    setLoading(true);
    try {
      const rec = await doctorService.getPatientRecords(id);
      setBundle(rec);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to load patient records.'
      );
    } finally {
      setLoading(false);
    }
  };

  if (loading) return <LoadingSpinner label="Loading authorised patient records..." fullPage />;
  if (error || !bundle) {
    return (
      <ErrorState
        message={error ?? 'No consented patient records available.'}
        onRetry={() => void handleSelectPatient(selectedId)}
      />
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="AUTHORISED CLINICAL VIEW"
        title="Patient Records"
        subtitle="Showing only record categories explicitly authorised by the patient."
        actions={
          <select
            value={selectedId}
            onChange={(e) => void handleSelectPatient(e.target.value)}
            aria-label="Select consented patient"
            className="h-10 px-3.5 rounded-xl border border-[#D3E1F2] bg-white text-sm font-semibold text-[#07152E] focus:outline-none focus:border-[#2879E8]"
          >
            {patients.map((p) => (
              <option key={p.id} value={p.id}>
                {p.fullName} ({p.age}y)
              </option>
            ))}
          </select>
        }
      />

      <DoctorExperiencePanel mode="records" />

      <Card variant="navy" className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold text-white">
            {bundle.patient.fullName}
          </h2>
          <p className="text-xs text-[#A8C4E6]">
            {bundle.patient.age}y • {bundle.patient.gender} • Conditions:{' '}
            {bundle.patient.conditions.join(', ')}
          </p>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {bundle.patient.grantedCategories.map((c) => (
            <Badge key={c} tone="cyan">
              {c}
            </Badge>
          ))}
        </div>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Verified Prescriptions */}
        <Card className="space-y-3">
          <h3 className="text-sm font-bold text-[#07152E] flex items-center gap-2">
            <Pill size={16} className="text-[#2879E8]" />
            Verified Prescriptions
          </h3>
          {bundle.prescriptions.map((rx) => (
            <div
              key={rx.id}
              className="p-3.5 rounded-xl bg-[#F8FBFF] border border-[#DCE7F5]"
            >
              <div className="flex justify-between items-center">
                <strong className="text-sm text-[#07152E]">
                  {rx.medicineName} ({rx.strength})
                </strong>
                <Badge tone="blue">{rx.status}</Badge>
              </div>
              <p className="text-xs text-[#5C718C] mt-1">
                {rx.dosage} • {rx.frequency} • {rx.duration}
              </p>
            </div>
          ))}
        </Card>

        {/* Lab Reports & Documents */}
        <Card className="space-y-3">
          <h3 className="text-sm font-bold text-[#07152E] flex items-center gap-2">
            <FlaskConical size={16} className="text-[#2879E8]" />
            Verified Lab Reports &amp; Documents
          </h3>
          {bundle.documents.map((doc) => (
            <div
              key={doc.id}
              className="p-3.5 rounded-xl bg-[#F8FBFF] border border-[#DCE7F5] space-y-2"
            >
              <div className="flex items-center justify-between">
                <span className="text-sm font-bold text-[#07152E] flex items-center gap-1.5">
                  <FileText size={14} className="text-[#2879E8]" />
                  {doc.title}
                </span>
                <Badge tone="green">Verified</Badge>
              </div>
              {doc.extractedLabs.map((l) => (
                <p key={l.id} className="text-xs text-[#344E70]">
                  {l.testName}: <strong>{l.result}</strong> {l.units}
                </p>
              ))}
            </div>
          ))}
        </Card>

        {/* Timeline */}
        <Card className="space-y-3">
          <h3 className="text-sm font-bold text-[#07152E] flex items-center gap-2">
            <Activity size={16} className="text-[#2879E8]" />
            Authorised Timeline
          </h3>
          {bundle.timeline.map((evt) => (
            <div
              key={evt.id}
              className="p-3.5 rounded-xl bg-[#F8FBFF] border border-[#DCE7F5]"
            >
              <div className="flex justify-between text-xs">
                <strong className="text-[#07152E]">{evt.title}</strong>
                <span className="text-[#6B84A3]">{formatDate(evt.date)}</span>
              </div>
              <p className="text-xs text-[#5C718C] mt-1">{evt.subtitle}</p>
            </div>
          ))}
        </Card>

        {/* Safety Alerts */}
        <Card className="space-y-3">
          <h3 className="text-sm font-bold text-[#07152E] flex items-center gap-2">
            <ShieldAlert size={16} className="text-amber-600" />
            Medicine Safety Alerts
          </h3>
          {!bundle.safetyAccessGranted ? (
            <p className="text-xs text-[#5C718C]">Safety analysis is outside the patient&apos;s consent scope.</p>
          ) : bundle.safetyAlerts.length === 0 ? (
            <p className="text-xs text-[#5C718C]">
              No active safety alerts for this patient.
            </p>
          ) : (
            bundle.safetyAlerts.map((al) => (
              <div
                key={al.id}
                className="p-3.5 rounded-xl bg-amber-50/70 border border-amber-200 space-y-1"
              >
                <div className="flex justify-between items-center">
                  <strong className="text-xs text-amber-950">{al.title}</strong>
                  <Badge tone="amber">{al.severity}</Badge>
                </div>
                <p className="text-xs text-amber-900">{al.reason}</p>
              </div>
            ))
          )}
        </Card>
      </div>
    </div>
  );
}
