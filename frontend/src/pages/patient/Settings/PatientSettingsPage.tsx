import { useEffect, useState, type FormEvent } from 'react';
import {
  CheckCircle2,
  Clock,
  History,
  ShieldCheck,
  UserCheck,
  UserX,
} from 'lucide-react';
import { useAuth } from '../../../context/AuthContext';
import { patientService } from '../../../services/patientService';
import {
  AVAILABLE_DOCTORS,
  consentService,
} from '../../../services/consentService';
import type {
  ConsentAuditEntry,
  ConsentCategory,
  ConsentGrant,
  PatientUser,
} from '../../../types';
import { daysUntil, formatDate } from '../../../utils/formatters';
import { PageHeader } from '../../../components/common/PageHeader';
import { InsightExperiencePanel } from '../../../components/experience/InsightExperiencePanel';
import { LoadingSpinner } from '../../../components/common/LoadingSpinner';
import { ErrorState } from '../../../components/common/ErrorState';
import { ConfirmDialog } from '../../../components/common/ConfirmDialog';
import { Card } from '../../../components/ui/Card';
import { Badge } from '../../../components/ui/Badge';
import { Button } from '../../../components/ui/Button';
import { Input } from '../../../components/ui/Input';

const ALL_CATEGORIES: ConsentCategory[] = [
  'Prescriptions',
  'Lab Reports',
  'Medical Timeline',
  'Medicine Safety Alerts',
  'AI Health Summary',
];

export function PatientSettingsPage() {
  const { user, updateUserProfile } = useAuth();
  const patient = user as PatientUser | null;
  const [phone, setPhone] = useState(patient?.contactNumber ?? '');
  const [bloodGroup, setBloodGroup] = useState(patient?.bloodGroup ?? '');
  const [allergies, setAllergies] = useState((patient?.allergies ?? []).join(', '));
  const [conditions, setConditions] = useState((patient?.chronicConditions ?? []).join(', '));
  const [profileNotice, setProfileNotice] = useState('');

  const [grants, setGrants] = useState<ConsentGrant[]>([]);
  const [auditLog, setAuditLog] = useState<ConsentAuditEntry[]>([]);
  const [doctors, setDoctors] = useState<typeof AVAILABLE_DOCTORS>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Grant form state
  const [selectedDoctorId, setSelectedDoctorId] = useState('');
  const [selectedCategories, setSelectedCategories] = useState<
    ConsentCategory[]
  >(['Prescriptions', 'Lab Reports']);
  const [durationDays, setDurationDays] = useState(30);
  const [isGranting, setIsGranting] = useState(false);
  const [grantFeedback, setGrantFeedback] = useState<string | null>(null);

  // Revoke dialog state
  const [revokeTarget, setRevokeTarget] = useState<ConsentGrant | null>(null);
  const [isRevoking, setIsRevoking] = useState(false);

  const loadConsentData = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await consentService.listGrants();
      setGrants(data.grants);
      setAuditLog(data.auditLog);
      const doctorList = await consentService.listDoctors();
      setDoctors(doctorList);
      setSelectedDoctorId((current) => current || doctorList[0]?.id || '');
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to load consent settings.'
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadConsentData();
  }, []);

  const toggleCategory = (cat: ConsentCategory) => {
    setSelectedCategories((prev) =>
      prev.includes(cat) ? prev.filter((c) => c !== cat) : [...prev, cat]
    );
  };

  const handleGrantSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (selectedCategories.length === 0) return;

    setIsGranting(true);
    setGrantFeedback(null);
    try {
      const created = await consentService.grantAccess({
        doctorId: selectedDoctorId,
        categories: selectedCategories,
        durationDays,
      });
      setGrantFeedback(
        `Access granted to ${created.doctorName} for ${durationDays} days.`
      );
      await loadConsentData();
    } finally {
      setIsGranting(false);
    }
  };

  const handleConfirmRevoke = async () => {
    if (!revokeTarget) return;
    setIsRevoking(true);
    try {
      await consentService.revokeAccess(revokeTarget.id);
      setRevokeTarget(null);
      await loadConsentData();
    } finally {
      setIsRevoking(false);
    }
  };

  if (loading) return <LoadingSpinner label="Loading consent & profile..." fullPage />;
  if (error) return <ErrorState message={error} onRetry={loadConsentData} />;

  return (
    <div className="space-y-7">
      <PageHeader
        eyebrow="CONSENT & ACCESS CONTROL"
        title="Consent Management & Profile"
        subtitle="You control which doctors can view your records, which categories they see, and when access expires."
      />

      <InsightExperiencePanel kind="settings" />

      {/* Patient Identity Summary */}
      <Card variant="ice" className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div>
          <p className="text-xs text-[#5C718C]">Patient Name</p>
          <p className="text-sm font-bold text-[#07152E]">
            {patient?.fullName ?? '—'}
          </p>
        </div>
        <div>
          <p className="text-xs text-[#5C718C]">Email</p>
          <p className="text-sm font-semibold text-[#07152E]">
            {patient?.email ?? '—'}
          </p>
        </div>
        <div>
          <p className="text-xs text-[#5C718C]">Contact</p>
          <p className="text-sm font-semibold text-[#07152E]">
            {patient?.contactNumber ?? '—'}
          </p>
        </div>
      </Card>

      <Card className="space-y-4">
        <div><h2 className="text-base font-bold text-[#07152E]">Patient Profile</h2><p className="text-xs text-[#6B84A3]">Patient-supplied profile information is not a clinical assessment.</p></div>
        <form className="grid grid-cols-1 sm:grid-cols-2 gap-3" onSubmit={async (event) => {
          event.preventDefault(); setProfileNotice('');
          try {
            await patientService.updateProfile({ phone, blood_group: bloodGroup, allergies: allergies.split(',').map((v) => v.trim()).filter(Boolean), chronic_conditions: conditions.split(',').map((v) => v.trim()).filter(Boolean) });
            updateUserProfile({ contactNumber: phone, bloodGroup, allergies: allergies.split(',').map((v) => v.trim()).filter(Boolean), chronicConditions: conditions.split(',').map((v) => v.trim()).filter(Boolean) } as Partial<PatientUser>);
            setProfileNotice('Profile saved. Medical information remains patient-reported.');
          } catch (err) { setProfileNotice(err instanceof Error ? err.message : 'Unable to save profile.'); }
        }}>
          <Input label="Phone" value={phone} onChange={(e) => setPhone(e.target.value)} />
          <Input label="Blood group" value={bloodGroup} onChange={(e) => setBloodGroup(e.target.value)} placeholder="e.g. O+" />
          <Input label="Allergies (comma separated)" value={allergies} onChange={(e) => setAllergies(e.target.value)} />
          <Input label="Conditions (comma separated)" value={conditions} onChange={(e) => setConditions(e.target.value)} />
          <div className="sm:col-span-2 flex items-center gap-3"><Button type="submit">Save Profile</Button>{profileNotice && <span role="status" className="text-xs text-[#1559C5]">{profileNotice}</span>}</div>
        </form>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Grant New Access */}
        <Card className="lg:col-span-5 space-y-5">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-[#E8F2FF] text-[#1559C5] flex items-center justify-center">
              <UserCheck size={18} />
            </div>
            <div>
              <h2 className="text-base font-bold text-[#07152E]">
                Grant Doctor Access
              </h2>
              <p className="text-xs text-[#6B84A3]">
                Time-bound, category-specific permission
              </p>
            </div>
          </div>

          <form onSubmit={handleGrantSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-[#334E6F] mb-1.5">
                Select Doctor
              </label>
              <select
                value={selectedDoctorId}
                onChange={(e) => setSelectedDoctorId(e.target.value)}
                className="w-full h-11 px-3.5 rounded-xl border border-[#D3E1F2] bg-white text-sm text-[#0F2544] focus:outline-none focus:border-[#2879E8]"
              >
                {doctors.map((doc) => (
                  <option key={doc.id} value={doc.id}>
                    {doc.name} — {doc.speciality}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-[#334E6F] mb-2">
                Select Record Categories
              </label>
              <div className="space-y-2">
                {ALL_CATEGORIES.map((cat) => {
                  const checked = selectedCategories.includes(cat);
                  return (
                    <label
                      key={cat}
                      className={`flex items-center gap-2.5 p-2.5 rounded-xl border text-xs font-semibold cursor-pointer transition-colors ${
                        checked
                          ? 'bg-[#EEF5FF] border-[#2879E8] text-[#07152E]'
                          : 'bg-white border-[#DCE7F5] text-[#5C718C]'
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleCategory(cat)}
                        className="accent-[#2879E8]"
                      />
                      <span>{cat}</span>
                    </label>
                  );
                })}
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-[#334E6F] mb-1.5">
                Access Duration
              </label>
              <select
                value={durationDays}
                onChange={(e) => setDurationDays(Number(e.target.value))}
                className="w-full h-11 px-3.5 rounded-xl border border-[#D3E1F2] bg-white text-sm text-[#0F2544] focus:outline-none focus:border-[#2879E8]"
              >
                <option value={7}>7 days</option>
                <option value={14}>14 days</option>
                <option value={30}>30 days</option>
                <option value={90}>90 days</option>
              </select>
            </div>

            {grantFeedback && (
              <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 flex items-center gap-2">
                <CheckCircle2 size={15} />
                <span>{grantFeedback}</span>
              </div>
            )}

            <Button
              type="submit"
              className="w-full"
              isLoading={isGranting}
              disabled={selectedCategories.length === 0 || !selectedDoctorId}
              leftIcon={<ShieldCheck size={16} />}
            >
              Grant Consented Access
            </Button>
          </form>
        </Card>

        {/* Active & Past Grants + Audit Log */}
        <div className="lg:col-span-7 space-y-6">
          <Card className="space-y-4">
            <h2 className="text-base font-bold text-[#07152E]">
              Active &amp; Past Access Grants
            </h2>
            <div className="space-y-3">
              {grants.map((grant) => (
                <div
                  key={grant.id}
                  className="p-4 rounded-2xl bg-[#F8FBFF] border border-[#DCE7F5] space-y-3"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <h3 className="text-sm font-bold text-[#07152E]">
                        {grant.doctorName}
                      </h3>
                      <p className="text-xs text-[#5C718C]">
                        {grant.doctorSpeciality} • {grant.hospitalOrClinic}
                      </p>
                    </div>
                    <Badge
                      tone={
                        grant.status === 'ACTIVE'
                          ? 'green'
                          : grant.status === 'EXPIRED'
                          ? 'amber'
                          : 'red'
                      }
                    >
                      {grant.status}
                    </Badge>
                  </div>

                  <div className="flex flex-wrap gap-1.5">
                    {grant.categories.map((c) => (
                      <Badge key={c} tone="blue">
                        {c}
                      </Badge>
                    ))}
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[#E6EFFA] text-xs text-[#6B84A3]">
                    <span className="inline-flex items-center gap-1.5">
                      <Clock size={13} />
                      Expires {formatDate(grant.expiresAt)} (
                      {daysUntil(grant.expiresAt)}d left)
                    </span>

                    {grant.status === 'ACTIVE' && (
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={() => setRevokeTarget(grant)}
                        leftIcon={<UserX size={13} />}
                      >
                        Revoke Access
                      </Button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </Card>

          <Card className="space-y-4">
            <h2 className="text-base font-bold text-[#07152E] flex items-center gap-2">
              <History size={17} className="text-[#2879E8]" />
              Access History Audit Log
            </h2>
            <div className="divide-y divide-[#EDF3FA]">
              {auditLog.map((entry) => (
                <div
                  key={entry.id}
                  className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-1.5 text-xs"
                >
                  <div>
                    <span className="font-bold text-[#07152E]">
                      {entry.action}
                    </span>{' '}
                    •{' '}
                    <span className="font-semibold text-[#2879E8]">
                      {entry.doctorName}
                    </span>
                    <p className="text-[#5C718C] mt-0.5">{entry.details}</p>
                  </div>
                  <span className="text-[#7A90AC] shrink-0">
                    {formatDate(entry.timestamp)}
                  </span>
                </div>
              ))}
            </div>
          </Card>
        </div>
      </div>

      <ConfirmDialog
        isOpen={Boolean(revokeTarget)}
        onClose={() => setRevokeTarget(null)}
        onConfirm={handleConfirmRevoke}
        isDanger
        isLoading={isRevoking}
        title="Revoke Doctor Access?"
        description={`This will immediately revoke ${
          revokeTarget?.doctorName ?? 'this doctor'
        }'s access to your shared medical categories.`}
        confirmLabel="Revoke Access"
      />
    </div>
  );
}
