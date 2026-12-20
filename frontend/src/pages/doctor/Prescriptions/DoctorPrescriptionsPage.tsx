import { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { CheckCircle2, Pill } from 'lucide-react';
import { useAuth } from '../../../context/AuthContext';
import { doctorService } from '../../../services/doctorService';
import { prescriptionService } from '../../../services/prescriptionService';
import type { ConsentedPatient, PrescriptionRecord } from '../../../types';
import { formatDate } from '../../../utils/formatters';
import { PageHeader } from '../../../components/common/PageHeader';
import { DoctorExperiencePanel } from '../../../components/experience/DoctorExperiencePanel';
import { LoadingSpinner } from '../../../components/common/LoadingSpinner';
import { Card } from '../../../components/ui/Card';
import { Input } from '../../../components/ui/Input';
import { Button } from '../../../components/ui/Button';
import { Badge } from '../../../components/ui/Badge';

const rxSchema = z.object({
  patientId: z.string().min(1, 'Select a consented patient.'),
  medicine: z.string().min(2, 'Medicine name is required.'),
  strength: z.string().min(1, 'Strength is required.'),
  dosage: z.string().min(1, 'Dosage is required.'),
  frequency: z.string().min(1, 'Frequency is required.'),
  duration: z.string().min(1, 'Duration is required.'),
  instructions: z.string().min(2, 'Instructions are required.'),
});

type RxFormValues = z.infer<typeof rxSchema>;

export function DoctorPrescriptionsPage() {
  const { user } = useAuth();
  const [patients, setPatients] = useState<ConsentedPatient[]>([]);
  const [recentRx, setRecentRx] = useState<PrescriptionRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<RxFormValues>({
    resolver: zodResolver(rxSchema),
  });

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const [patList, rxList] = await Promise.all([
          doctorService.listConsentedPatients(),
          prescriptionService.listPatientPrescriptions(),
        ]);
        setPatients(patList);
        setRecentRx(rxList);
      } finally {
        setLoading(false);
      }
    };
    void load();
  }, []);

  const onSubmit = async (values: RxFormValues) => {
    setSubmitting(true);
    setSuccessMsg(null);
    try {
      const created = await prescriptionService.createDoctorPrescription(
        values,
        user?.fullName ?? 'Dr. Ananya Deshmukh'
      );
      setRecentRx((prev) => [created, ...prev]);
      setSuccessMsg(
        `Prescription for ${created.medicineName} submitted for backend validation.`
      );
      reset({ patientId: values.patientId });
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <LoadingSpinner label="Loading prescription workspace..." fullPage />;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="CLINICAL PRESCRIBING"
        title="Draft & Submit Prescriptions"
        subtitle="Draft structured prescriptions for consented patients. The backend validates and persists final records."
      />

      <DoctorExperiencePanel mode="prescriptions" />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card className="lg:col-span-6 space-y-5">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-[#E8F2FF] text-[#1559C5] flex items-center justify-center">
              <Pill size={18} />
            </div>
            <h2 className="text-base font-bold text-[#07152E]">
              New Prescription Draft
            </h2>
          </div>

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-[#334E6F] mb-1.5">
                Consented Patient
              </label>
              <select
                className="w-full h-11 px-3.5 rounded-xl border border-[#D3E1F2] bg-white text-sm text-[#0F2544] focus:outline-none focus:border-[#2879E8]"
                {...register('patientId')}
              >
                <option value="">Select patient...</option>
                {patients.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.fullName} ({p.age}y)
                  </option>
                ))}
              </select>
              {errors.patientId && (
                <p className="mt-1 text-xs text-red-600">
                  {errors.patientId.message}
                </p>
              )}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <Input
                label="Medicine"
                placeholder="e.g. Amoxicillin / Azithromycin"
                error={errors.medicine?.message}
                {...register('medicine')}
              />
              <Input
                label="Strength"
                placeholder="e.g. 500 mg"
                error={errors.strength?.message}
                {...register('strength')}
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <Input
                label="Dosage"
                placeholder="1 tablet"
                error={errors.dosage?.message}
                {...register('dosage')}
              />
              <Input
                label="Frequency"
                placeholder="Twice daily"
                error={errors.frequency?.message}
                {...register('frequency')}
              />
              <Input
                label="Duration"
                placeholder="5 days"
                error={errors.duration?.message}
                {...register('duration')}
              />
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-[#334E6F] mb-1.5">
                Instructions
              </label>
              <textarea
                rows={3}
                placeholder="Take after meals with water..."
                className="w-full p-3.5 rounded-xl border border-[#D3E1F2] bg-white text-sm text-[#0F2544] focus:outline-none focus:border-[#2879E8]"
                {...register('instructions')}
              />
              {errors.instructions && (
                <p className="mt-1 text-xs text-red-600">
                  {errors.instructions.message}
                </p>
              )}
            </div>

            {successMsg && (
              <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 flex items-center gap-2">
                <CheckCircle2 size={15} />
                <span>{successMsg}</span>
              </div>
            )}

            <Button type="submit" className="w-full" isLoading={submitting}>
              Submit Prescription Draft
            </Button>
          </form>
        </Card>

        <Card className="lg:col-span-6 space-y-4">
          <h2 className="text-base font-bold text-[#07152E]">
            Recent Prescriptions Issued
          </h2>
          <div className="space-y-3">
            {recentRx.map((rx) => (
              <div
                key={rx.id}
                className="p-4 rounded-2xl bg-[#F8FBFF] border border-[#DCE7F5] space-y-1.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <strong className="text-sm text-[#07152E]">
                    {rx.medicineName} ({rx.strength})
                  </strong>
                  <Badge tone="blue">{rx.status}</Badge>
                </div>
                <p className="text-xs text-[#5C718C]">
                  {rx.dosage} • {rx.frequency} • {rx.duration}
                </p>
                {rx.instructions && (
                  <p className="text-xs text-[#344E70]">{rx.instructions}</p>
                )}
                <p className="text-[11px] text-[#7A90AC]">
                  {formatDate(rx.date)}
                </p>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
