import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BadgeCheck,
  ClipboardList,
  Clock,
  FolderHeart,
  ShieldAlert,
  Users,
} from 'lucide-react';
import { useAuth } from '../../../context/AuthContext';
import { doctorService } from '../../../services/doctorService';
import type {
  ConsentedPatient,
  ConsultationNote,
  DoctorUser,
} from '../../../types';
import { daysUntil, formatDate } from '../../../utils/formatters';
import { PageHeader } from '../../../components/common/PageHeader';
import { LoadingSpinner } from '../../../components/common/LoadingSpinner';
import { ErrorState } from '../../../components/common/ErrorState';
import { Card } from '../../../components/ui/Card';
import { Badge } from '../../../components/ui/Badge';
import { Button } from '../../../components/ui/Button';
import { MedicalIntelligenceScene } from '../../../components/three/MedicalIntelligenceScene';

export function DoctorDashboardPage() {
  const { user } = useAuth();
  const doctor = user as DoctorUser | null;

  const [patients, setPatients] = useState<ConsentedPatient[]>([]);
  const [consultations, setConsultations] = useState<ConsultationNote[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [patList, consList] = await Promise.all([
        doctorService.listConsentedPatients(),
        doctorService.listConsultations(),
      ]);
      setPatients(patList);
      setConsultations(consList);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to load doctor dashboard.'
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, []);

  if (loading) return <LoadingSpinner label="Loading clinical workspace..." fullPage />;
  if (error) return <ErrorState message={error} onRetry={loadData} />;

  const totalAlerts = patients.reduce(
    (sum, p) => sum + (p.activeAlertsCount ?? 0),
    0
  );
  const alertCountsKnown = patients.every((p) => p.activeAlertsCount !== null);

  return (
    <div className="space-y-7">
      <PageHeader
        eyebrow="DOCTOR PORTAL"
        title={`Welcome, ${doctor?.fullName ?? 'Doctor'}`}
        subtitle={`${doctor?.speciality ?? 'Clinician'} • ${
          doctor?.hospitalOrClinic ?? 'VEYRA Partner Clinic'
        }`}
        actions={
          <>
            <Badge
              tone={
                doctor?.verificationStatus === 'VERIFIED'
                  ? 'green'
                  : doctor?.verificationStatus === 'PENDING'
                  ? 'amber'
                  : 'red'
              }
            >
              <BadgeCheck size={13} />
              Verification: {doctor?.verificationStatus ?? 'PENDING'}
            </Badge>
            <Link to="/doctor/prescriptions">
              <Button size="sm">Draft Prescription</Button>
            </Link>
          </>
        }
      />

      <MedicalIntelligenceScene compact label="Interactive connected care visualization" />

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card variant="elevated" className="flex items-center gap-4">
          <div className="w-12 h-12 rounded-2xl bg-[#E8F2FF] text-[#1559C5] flex items-center justify-center shrink-0">
            <Users size={22} />
          </div>
          <div>
            <p className="text-xs font-semibold text-[#6B84A3]">
              Consented Patients
            </p>
            <p className="text-2xl font-bold text-[#07152E]">
              {patients.length}
            </p>
            <p className="text-[11px] text-[#2879E8]">Explicitly shared</p>
          </div>
        </Card>

        <Card variant="elevated" className="flex items-center gap-4">
          <div className="w-12 h-12 rounded-2xl bg-[#E6F8FF] text-[#0284C7] flex items-center justify-center shrink-0">
            <ClipboardList size={22} />
          </div>
          <div>
            <p className="text-xs font-semibold text-[#6B84A3]">
              Consultations
            </p>
            <p className="text-2xl font-bold text-[#07152E]">
              {consultations.length}
            </p>
            <p className="text-[11px] text-[#5C718C]">Logged notes</p>
          </div>
        </Card>

        <Card variant="elevated" className="flex items-center gap-4">
          <div className="w-12 h-12 rounded-2xl bg-amber-50 text-amber-600 flex items-center justify-center shrink-0">
            <ShieldAlert size={22} />
          </div>
          <div>
            <p className="text-xs font-semibold text-[#6B84A3]">
              Active Safety Flags
            </p>
            <p className="text-2xl font-bold text-[#07152E]">{alertCountsKnown ? totalAlerts : '—'}</p>
            <p className="text-[11px] text-amber-700">Across consented list</p>
          </div>
        </Card>

        <Card variant="navy" className="flex items-center gap-4">
          <div className="w-12 h-12 rounded-2xl bg-white/10 text-[#63C9F5] flex items-center justify-center shrink-0">
            <FolderHeart size={22} />
          </div>
          <div>
            <p className="text-xs font-semibold text-[#A8C4E6]">
              Pending Reviews
            </p>
            <p className="text-2xl font-bold text-white">2</p>
            <p className="text-[11px] text-[#63C9F5]">Patient-shared files</p>
          </div>
        </Card>
      </div>

      {/* Consented Patients & Consultations */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card className="lg:col-span-7 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-[#07152E]">
              Consented Patients
            </h2>
            <Link
              to="/doctor/patients"
              className="text-xs font-semibold text-[#2879E8] hover:underline inline-flex items-center gap-1"
            >
              View Directory <ArrowRight size={13} />
            </Link>
          </div>

          <div className="space-y-3">
            {patients.map((pat) => (
              <Link
                key={pat.id}
                to={`/doctor/records?patient=${pat.id}`}
                className="block p-4 rounded-2xl bg-[#F8FBFF] border border-[#DCE7F5] hover:border-[#2879E8] transition-all"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="text-sm font-bold text-[#07152E]">
                      {pat.fullName}{' '}
                      <span className="font-normal text-[#5C718C]">
                        ({pat.age}y, {pat.gender})
                      </span>
                    </p>
                    <p className="text-xs text-[#6B84A3] mt-0.5">
                      Categories: {pat.grantedCategories.join(', ')}
                    </p>
                  </div>
                  <Badge
                    tone={
                      pat.accessStatus === 'EXPIRING_SOON' ? 'amber' : 'green'
                    }
                  >
                    <Clock size={12} />
                    {daysUntil(pat.consentExpiresAt)}d left
                  </Badge>
                </div>
              </Link>
            ))}
          </div>
        </Card>

        <Card className="lg:col-span-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-[#07152E]">
              Recent Consultations
            </h2>
            <Link
              to="/doctor/consultations"
              className="text-xs font-semibold text-[#2879E8] hover:underline inline-flex items-center gap-1"
            >
              All Notes <ArrowRight size={13} />
            </Link>
          </div>
          <div className="space-y-3">
            {consultations.map((c) => (
              <div
                key={c.id}
                className="p-4 rounded-2xl bg-[#F8FBFF] border border-[#E1ECF8] space-y-1.5"
              >
                <div className="flex items-center justify-between text-xs">
                  <strong className="text-[#07152E]">{c.patientName}</strong>
                  <span className="text-[#6B84A3]">{formatDate(c.date)}</span>
                </div>
                <p className="text-xs font-semibold text-[#2879E8]">
                  {c.chiefComplaint}
                </p>
                <p className="text-xs text-[#5C718C] line-clamp-2">{c.notes}</p>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
