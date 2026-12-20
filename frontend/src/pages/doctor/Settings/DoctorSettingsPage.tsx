import { BadgeCheck, Building2, Mail, Stethoscope } from 'lucide-react';
import { useAuth } from '../../../context/AuthContext';
import type { DoctorUser } from '../../../types';
import { PageHeader } from '../../../components/common/PageHeader';
import { DoctorExperiencePanel } from '../../../components/experience/DoctorExperiencePanel';
import { Card } from '../../../components/ui/Card';
import { Badge } from '../../../components/ui/Badge';

export function DoctorSettingsPage() {
  const { user } = useAuth();
  const doctor = user as DoctorUser | null;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="CLINICIAN PROFILE"
        title="Profile & Verification"
        subtitle="Your medical registration details and backend verification status."
      />

      <DoctorExperiencePanel mode="settings" />

      <Card variant="elevated" className="max-w-2xl space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-[#EDF3FA]">
          <div>
            <h2 className="text-lg font-bold text-[#07152E]">
              {doctor?.fullName ?? 'Doctor'}
            </h2>
            <p className="text-xs text-[#6B84A3]">@{doctor?.username}</p>
          </div>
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
            Status: {doctor?.verificationStatus ?? 'PENDING'}
          </Badge>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
          <div className="flex items-start gap-2.5">
            <Mail size={16} className="text-[#2879E8] mt-0.5" />
            <div>
              <p className="text-xs text-[#6B84A3]">Email</p>
              <p className="font-semibold text-[#07152E]">{doctor?.email}</p>
            </div>
          </div>

          <div className="flex items-start gap-2.5">
            <Stethoscope size={16} className="text-[#2879E8] mt-0.5" />
            <div>
              <p className="text-xs text-[#6B84A3]">Speciality</p>
              <p className="font-semibold text-[#07152E]">
                {doctor?.speciality ?? '—'}
              </p>
            </div>
          </div>

          <div className="flex items-start gap-2.5">
            <BadgeCheck size={16} className="text-[#2879E8] mt-0.5" />
            <div>
              <p className="text-xs text-[#6B84A3]">Medical Registration No.</p>
              <p className="font-semibold text-[#07152E]">
                {doctor?.medicalRegistrationNumber ?? '—'}
              </p>
            </div>
          </div>

          <div className="flex items-start gap-2.5">
            <Building2 size={16} className="text-[#2879E8] mt-0.5" />
            <div>
              <p className="text-xs text-[#6B84A3]">Hospital / Clinic</p>
              <p className="font-semibold text-[#07152E]">
                {doctor?.hospitalOrClinic ?? '—'}
              </p>
            </div>
          </div>
        </div>
      </Card>
    </div>
  );
}
