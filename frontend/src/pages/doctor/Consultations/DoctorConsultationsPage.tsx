import { useEffect, useState, type FormEvent } from 'react';
import { ClipboardList, FileText, Plus } from 'lucide-react';
import { useAuth } from '../../../context/AuthContext';
import { doctorService } from '../../../services/doctorService';
import type { ConsentedPatient, ConsultationNote } from '../../../types';
import { formatDate } from '../../../utils/formatters';
import { PageHeader } from '../../../components/common/PageHeader';
import { DoctorExperiencePanel } from '../../../components/experience/DoctorExperiencePanel';
import { LoadingSpinner } from '../../../components/common/LoadingSpinner';
import { ErrorState } from '../../../components/common/ErrorState';
import { Card } from '../../../components/ui/Card';
import { Badge } from '../../../components/ui/Badge';
import { Button } from '../../../components/ui/Button';
import { Input } from '../../../components/ui/Input';

export function DoctorConsultationsPage() {
  const { user } = useAuth();
  const [consultations, setConsultations] = useState<ConsultationNote[]>([]);
  const [patients, setPatients] = useState<ConsentedPatient[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [patientId, setPatientId] = useState('');
  const [chiefComplaint, setChiefComplaint] = useState('');
  const [notes, setNotes] = useState('');
  const [saving, setSaving] = useState(false);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [cons, pats] = await Promise.all([
        doctorService.listConsultations(),
        doctorService.listConsentedPatients(),
      ]);
      setConsultations(cons);
      setPatients(pats);
      if (pats[0]) setPatientId(pats[0].id);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to load consultations.'
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const handleAddNote = async (e: FormEvent) => {
    e.preventDefault();
    if (!patientId || !chiefComplaint.trim() || !notes.trim()) return;
    setSaving(true);
    try {
      const pat = patients.find((p) => p.id === patientId);
      const created = await doctorService.addConsultationNote({
        patientId,
        patientName: pat?.fullName ?? 'Patient',
        doctorName: user?.fullName ?? 'Dr. Ananya Deshmukh',
        date: new Date().toISOString().slice(0, 10),
        chiefComplaint: chiefComplaint.trim(),
        notes: notes.trim(),
        attributedRecordTitles: ['Patient-Consented Summary'],
      });
      setConsultations((prev) => [created, ...prev]);
      setChiefComplaint('');
      setNotes('');
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <LoadingSpinner label="Loading consultations..." fullPage />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="CONSULTATION LOG"
        title="Consultations"
        subtitle="Consultation history with attributed patient records and clinical notes."
      />

      <DoctorExperiencePanel mode="consultations" />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card className="lg:col-span-5 space-y-4">
          <h2 className="text-base font-bold text-[#07152E] flex items-center gap-2">
            <Plus size={17} className="text-[#2879E8]" />
            Log Consultation Note
          </h2>
          <form onSubmit={handleAddNote} className="space-y-3.5">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-[#334E6F] mb-1.5">
                Patient
              </label>
              <select
                value={patientId}
                onChange={(e) => setPatientId(e.target.value)}
                className="w-full h-11 px-3.5 rounded-xl border border-[#D3E1F2] bg-white text-sm text-[#0F2544]"
              >
                {patients.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.fullName}
                  </option>
                ))}
              </select>
            </div>

            <Input
              label="Chief Complaint / Focus"
              placeholder="e.g. Follow-up on blood pressure"
              value={chiefComplaint}
              onChange={(e) => setChiefComplaint(e.target.value)}
              required
            />

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-[#334E6F] mb-1.5">
                Clinical Notes
              </label>
              <textarea
                rows={4}
                placeholder="Observations, plan, and follow-up guidance..."
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                required
                className="w-full p-3.5 rounded-xl border border-[#D3E1F2] bg-white text-sm text-[#0F2544]"
              />
            </div>

            <Button type="submit" className="w-full" isLoading={saving}>
              Save Consultation Note
            </Button>
          </form>
        </Card>

        <div className="lg:col-span-7 space-y-4">
          {consultations.map((c) => (
            <Card key={c.id} variant="elevated" className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <ClipboardList size={16} className="text-[#2879E8]" />
                  <h3 className="text-base font-bold text-[#07152E]">
                    {c.patientName}
                  </h3>
                </div>
                <Badge tone="blue">{formatDate(c.date)}</Badge>
              </div>
              <p className="text-xs font-semibold text-[#1559C5]">
                {c.chiefComplaint} • {c.doctorName}
              </p>
              <p className="text-sm text-[#4A6280] leading-relaxed">{c.notes}</p>
              <div className="pt-2 border-t border-[#EDF3FA] flex flex-wrap gap-2">
                {c.attributedRecordTitles.map((title) => (
                  <span
                    key={title}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#F3F8FF] text-[11px] font-medium text-[#344E70]"
                  >
                    <FileText size={12} className="text-[#2879E8]" />
                    {title}
                  </span>
                ))}
              </div>
            </Card>
          ))}
        </div>
      </div>
    </div>
  );
}
