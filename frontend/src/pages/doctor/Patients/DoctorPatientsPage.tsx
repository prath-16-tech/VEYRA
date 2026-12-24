import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Clock, Search, ShieldCheck, Users } from 'lucide-react';
import { doctorService } from '../../../services/doctorService';
import type { ConsentedPatient } from '../../../types';
import { daysUntil, formatDate } from '../../../utils/formatters';
import { PageHeader } from '../../../components/common/PageHeader';
import { DoctorExperiencePanel } from '../../../components/experience/DoctorExperiencePanel';
import { LoadingSpinner } from '../../../components/common/LoadingSpinner';
import { ErrorState } from '../../../components/common/ErrorState';
import { EmptyState } from '../../../components/common/EmptyState';
import { Card } from '../../../components/ui/Card';
import { Badge } from '../../../components/ui/Badge';
import { Input } from '../../../components/ui/Input';

export function DoctorPatientsPage() {
  const [patients, setPatients] = useState<ConsentedPatient[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');

  const loadPatients = async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await doctorService.listConsentedPatients();
      setPatients(list);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to load consented patients.'
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadPatients();
  }, []);

  const filtered = patients.filter((p) => {
    const q = search.trim().toLowerCase();
    return (
      !q ||
      p.fullName.toLowerCase().includes(q) ||
      p.conditions.some((c) => c.toLowerCase().includes(q))
    );
  });

  if (loading) return <LoadingSpinner label="Loading consented patients..." fullPage />;
  if (error) return <ErrorState message={error} onRetry={loadPatients} />;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="CONSENT-SCOPED DIRECTORY"
        title="My Patients"
        subtitle="Only patients who have explicitly granted you active, time-bound consent appear here."
      />

      <DoctorExperiencePanel mode="patients" />

      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="w-full sm:max-w-sm">
          <Input
            placeholder="Search consented patient or condition..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            leftIcon={<Search size={15} />}
          />
        </div>
        <div className="inline-flex items-center gap-2 text-xs text-[#344E70] bg-[#EEF5FF] px-3.5 py-2 rounded-xl border border-[#CFE1F7]">
          <ShieldCheck size={15} className="text-[#2879E8]" />
          <span>Backend enforces active consent on every record request</span>
        </div>
      </div>

      {filtered.length === 0 ? (
        <EmptyState
          title="No consented patients found"
          description="Patients appear here only after granting you explicit access in their VEYRA Consent settings."
          icon={<Users size={22} />}
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {filtered.map((pat) => (
            <Card key={pat.id} variant="elevated" className="flex flex-col justify-between space-y-4">
              <div className="space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h2 className="text-base font-bold text-[#07152E]">
                      {pat.fullName}
                    </h2>
                    <p className="text-xs text-[#6B84A3]">
                      {pat.age} yrs • {pat.gender} • Blood {pat.bloodGroup ?? '—'}
                    </p>
                  </div>
                  <Badge
                    tone={
                      pat.accessStatus === 'EXPIRING_SOON' ? 'amber' : 'green'
                    }
                  >
                    {pat.accessStatus === 'EXPIRING_SOON'
                      ? 'Expiring Soon'
                      : 'Active'}
                  </Badge>
                </div>

                <div className="flex flex-wrap gap-1.5">
                  {pat.grantedCategories.map((cat) => (
                    <Badge key={cat} tone="blue">
                      {cat}
                    </Badge>
                  ))}
                </div>

                <div className="text-xs text-[#5C718C] flex items-center gap-1.5">
                  <Clock size={13} className="text-[#2879E8]" />
                  <span>
                    Consent expires {formatDate(pat.consentExpiresAt)} (
                    {daysUntil(pat.consentExpiresAt)}d left)
                  </span>
                </div>
              </div>

              <div className="pt-3 border-t border-[#EDF3FA] flex items-center justify-between">
                <span className="text-xs font-semibold text-[#5C718C]">
                  {pat.activeAlertsCount === null ? 'Not analyzed' : `${pat.activeAlertsCount} safety flag(s)`}
                </span>
                <Link
                  to={`/doctor/records?patient=${pat.id}`}
                  className="inline-flex items-center gap-1.5 text-xs font-bold text-[#1559C5] hover:underline"
                >
                  View Records <ArrowRight size={13} />
                </Link>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
