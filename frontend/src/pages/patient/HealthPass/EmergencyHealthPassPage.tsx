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
import { healthPassService, type EmergencyPassSession } from '../../../services/healthPassService';
import { USE_MOCK_API } from '../../../services/apiClient';

export function EmergencyHealthPassPage() {
  const { user } = useAuth();
  const patient = user as PatientUser | null;
  const [explicitConsentEnabled, setExplicitConsentEnabled] = useState(false);
  const [passSession, setPassSession] = useState<EmergencyPassSession | null>(null);
  const [passError, setPassError] = useState<string | null>(null);
  const [passBusy, setPassBusy] = useState(false);

  const toggleEmergencyDisplay = async () => {
    setPassError(null);
    setPassBusy(true);
    try {
      if (explicitConsentEnabled) {
        if (!USE_MOCK_API && passSession) await healthPassService.revoke(passSession.tokenId);
        setExplicitConsentEnabled(false);
        setPassSession(null);
      } else {
        if (!USE_MOCK_API) setPassSession(await healthPassService.create());
        setExplicitConsentEnabled(true);
      }
    } catch (error) {
      setPassError(error instanceof Error ? error.message : 'Emergency access could not be enabled.');
    } finally {
      setPassBusy(false);
    }
  };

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
            onClick={() => void toggleEmergencyDisplay()}
            isLoading={passBusy}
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

      {passError && <Card className="border-red-200 bg-red-50 text-sm text-red-800" role="alert">{passError}</Card>}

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
                  {String(passSession?.data.full_name ?? patient?.fullName ?? '—')}
                </p>
              </div>
              <div>
                <p className="text-xs text-[#9BB6D9]">Date of Birth</p>
                <p className="text-base font-semibold text-white">
                  {String(passSession?.data.date_of_birth ?? (patient?.dateOfBirth ? formatDate(patient.dateOfBirth) : '—'))}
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
                  {String(passSession?.data.blood_group ?? patient?.bloodGroup ?? 'Not provided')}
                </p>
              </div>

              <div className="p-4 rounded-2xl bg-white/8 border border-white/10">
                <div className="flex items-center gap-2 text-xs text-[#63C9F5] font-semibold">
                  <PhoneCall size={15} />
                  Emergency Contact
                </div>
                <p className="text-sm font-bold text-white mt-1">
                  {String((passSession?.data.emergency_contact as { name?: string } | undefined)?.name ?? patient?.emergencyContact?.name ?? 'Not set')} (Contact)
                </p>
                <p className="text-xs text-[#BFD4EE]">
                  {String((passSession?.data.emergency_contact as { phone?: string } | undefined)?.phone ?? patient?.contactNumber ?? '—')}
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
                {((passSession?.data.allergies as string[] | undefined) ?? patient?.allergies ?? ['None documented']).map(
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
                {((passSession?.data.medical_conditions as string[] | undefined) ?? patient?.chronicConditions ?? ['None documented']).map((cond) => (
                  <Badge key={cond} tone="blue">
                    {cond}
                  </Badge>
                ))}
              </div>
            </div>
          </Card>
          {passSession && (
            <Card className="lg:col-span-12 space-y-2">
              <h3 className="text-sm font-bold text-[#07152E]">Emergency QR payload</h3>
              <p className="text-xs text-[#5C718C]">Opaque token only; no patient details are included. Expires {formatDate(passSession.expiresAt)}.</p>
              <code className="block break-all text-xs">{passSession.qrPayload}</code>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
