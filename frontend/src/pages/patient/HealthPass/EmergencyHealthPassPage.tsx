import { useState } from 'react';
import {
  AlertCircle,
  Droplets,
  Eye,
  EyeOff,
  HeartPulse,
  PhoneCall,
  ShieldCheck,
} from 'lucide-react';
import { useAuth } from '../../../context/AuthContext';
import type { PatientUser } from '../../../types';
import { formatDate } from '../../../utils/formatters';
import { PageHeader } from '../../../components/common/PageHeader';
import { Card } from '../../../components/ui/Card';
import { Badge } from '../../../components/ui/Badge';
import { Button } from '../../../components/ui/Button';
import { InsightExperiencePanel } from '../../../components/experience/InsightExperiencePanel';

export function EmergencyHealthPassPage() {
  const { user } = useAuth();
  const patient = user as PatientUser | null;
  const [explicitConsentEnabled, setExplicitConsentEnabled] = useState(false);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="CRITICAL ACCESS"
        title="Emergency HealthPass"
        subtitle="Quick-access emergency identity, allergies, conditions, and blood group. Private health information remains hidden without your explicit consent."
        actions={
          <Button
            variant={explicitConsentEnabled ? 'outline' : 'primary'}
            size="sm"
            onClick={() => setExplicitConsentEnabled((v) => !v)}
            leftIcon={
              explicitConsentEnabled ? <EyeOff size={15} /> : <Eye size={15} />
            }
          >
            {explicitConsentEnabled
              ? 'Hide Emergency Card'
              : 'Enable Emergency Display'}
          </Button>
        }
      />

      <InsightExperiencePanel kind="healthpass" />

      {!explicitConsentEnabled ? (
        <Card className="p-8 sm:p-10 text-center space-y-4">
          <div className="mx-auto w-14 h-14 rounded-2xl bg-[#EEF5FF] text-[#1559C5] flex items-center justify-center">
            <ShieldCheck size={28} />
          </div>
          <h2 className="text-lg font-bold text-[#07152E]">
            Emergency HealthPass is Protected
          </h2>
          <p className="text-sm text-[#5C718C] max-w-lg mx-auto leading-relaxed">
            To protect your privacy, VEYRA never exposes your allergies, conditions,
            or emergency contacts until you explicitly enable Emergency Display.
          </p>
          <div className="pt-2">
            <Button
              onClick={() => setExplicitConsentEnabled(true)}
              leftIcon={<Eye size={16} />}
            >
              I Consent to Display Emergency HealthPass
            </Button>
          </div>
        </Card>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <Card variant="navy" className="lg:col-span-7 space-y-6">
            <div className="flex items-center justify-between">
              <div className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-widest text-[#63C9F5]">
                <HeartPulse size={16} />
                VEYRA EMERGENCY HEALTHPASS
              </div>
              <Badge tone="cyan">Patient Consented</Badge>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <p className="text-xs text-[#9BB6D9]">Patient Name</p>
                <p className="text-lg font-bold text-white">
                  {patient?.fullName ?? '—'}
                </p>
              </div>
              <div>
                <p className="text-xs text-[#9BB6D9]">Date of Birth</p>
                <p className="text-base font-semibold text-white">
                  {patient?.dateOfBirth ? formatDate(patient.dateOfBirth) : '—'}
                </p>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-4 border-t border-white/15">
              <div className="p-4 rounded-2xl bg-white/8 border border-white/10">
                <div className="flex items-center gap-2 text-xs text-[#63C9F5] font-semibold">
                  <Droplets size={15} />
                  Blood Group
                </div>
                <p className="text-2xl font-extrabold text-white mt-1">
                  {patient?.bloodGroup ?? 'Not provided'}
                </p>
              </div>

              <div className="p-4 rounded-2xl bg-white/8 border border-white/10">
                <div className="flex items-center gap-2 text-xs text-[#63C9F5] font-semibold">
                  <PhoneCall size={15} />
                  Emergency Contact
                </div>
                <p className="text-sm font-bold text-white mt-1">
                  {patient?.emergencyContact?.name ?? 'Not set'} (
                  {patient?.emergencyContact?.relation ?? 'Contact'})
                </p>
                <p className="text-xs text-[#BFD4EE]">
                  {patient?.emergencyContact?.phone ?? patient?.contactNumber ?? '—'}
                </p>
              </div>
            </div>
          </Card>

          <Card className="lg:col-span-5 space-y-5">
            <div>
              <h3 className="text-sm font-bold text-[#07152E] flex items-center gap-2">
                <AlertCircle size={16} className="text-red-600" />
                Documented Allergies
              </h3>
              <div className="mt-3 flex flex-wrap gap-2">
                {(patient?.allergies?.length ? patient.allergies : ['None documented']).map(
                  (allergy) => (
                    <Badge key={allergy} tone="red">
                      {allergy}
                    </Badge>
                  )
                )}
              </div>
            </div>

            <div className="pt-4 border-t border-[#E6EFFA]">
              <h3 className="text-sm font-bold text-[#07152E]">
                Documented Conditions
              </h3>
              <div className="mt-3 flex flex-wrap gap-2">
                {(patient?.chronicConditions?.length
                  ? patient.chronicConditions
                  : ['None documented']
                ).map((cond) => (
                  <Badge key={cond} tone="blue">
                    {cond}
                  </Badge>
                ))}
              </div>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
