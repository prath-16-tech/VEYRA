import { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import {
  ArrowLeft,
  BadgeCheck,
  HeartPulse,
  Stethoscope,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import type { UserRole } from '../../types';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';

const patientSchema = z.object({
  fullName: z.string().min(2, 'Full name is required.'),
  username: z.string().min(3, 'Username must be at least 3 characters.'),
  email: z.string().email('Enter a valid email address.'),
  password: z.string().min(8, 'Password must be at least 8 characters.'),
  dateOfBirth: z.string().min(1, 'Date of birth is required.'),
  contactNumber: z.string().min(8, 'Enter a valid contact number.'),
});

const doctorSchema = z.object({
  fullName: z.string().min(2, 'Full name is required.'),
  username: z.string().min(3, 'Username must be at least 3 characters.'),
  email: z.string().email('Enter a valid email address.'),
  password: z.string().min(8, 'Password must be at least 8 characters.'),
  medicalRegistrationNumber: z
    .string()
    .min(4, 'Medical registration number is required.'),
  speciality: z.string().min(2, 'Speciality is required.'),
  hospitalOrClinic: z.string().min(2, 'Hospital or clinic name is required.'),
});

type PatientFormValues = z.infer<typeof patientSchema>;
type DoctorFormValues = z.infer<typeof doctorSchema>;

export function RegisterPage() {
  const [searchParams] = useSearchParams();
  const initialRole: UserRole =
    searchParams.get('role') === 'DOCTOR' ? 'DOCTOR' : 'PATIENT';
  const [role, setRole] = useState<UserRole>(initialRole);
  const [serverError, setServerError] = useState<string | null>(null);
  const { register: registerUser, isLoading } = useAuth();
  const navigate = useNavigate();

  const patientForm = useForm<PatientFormValues>({
    resolver: zodResolver(patientSchema),
  });

  const doctorForm = useForm<DoctorFormValues>({
    resolver: zodResolver(doctorSchema),
  });

  const onPatientSubmit = async (values: PatientFormValues) => {
    setServerError(null);
    try {
      await registerUser({ role: 'PATIENT', ...values });
      navigate('/patient/dashboard', { replace: true });
    } catch (err) {
      setServerError(
        err instanceof Error ? err.message : 'Registration failed.'
      );
    }
  };

  const onDoctorSubmit = async (values: DoctorFormValues) => {
    setServerError(null);
    try {
      await registerUser({ role: 'DOCTOR', ...values });
      navigate('/doctor/dashboard', { replace: true });
    } catch (err) {
      setServerError(
        err instanceof Error ? err.message : 'Registration failed.'
      );
    }
  };

  return (
    <div className="min-h-screen bg-[#F4F8FF] py-10 px-4 sm:px-6 flex items-center justify-center">
      <div className="w-full max-w-2xl bg-white rounded-3xl border border-[#DCE7F5] shadow-[0_24px_64px_rgba(7,21,46,0.08)] p-6 sm:p-10 space-y-6">
        <div className="flex items-center justify-between gap-4">
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#5C718C] hover:text-[#1559C5]"
          >
            <ArrowLeft size={14} />
            Home
          </Link>
          <span className="text-xs text-[#6B84A3]">
            Already registered?{' '}
            <Link
              to={`/login?role=${role}`}
              className="font-semibold text-[#1559C5] hover:underline"
            >
              Sign in
            </Link>
          </span>
        </div>

        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-[#07152E]">
            Create your VEYRA account
          </h1>
          <p className="text-sm text-[#5C718C] mt-1">
            Select your role to tailor your onboarding fields.
          </p>
        </div>

        {/* Role Selector */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <button
            type="button"
            onClick={() => setRole('PATIENT')}
            className={`p-4 rounded-2xl border text-left transition-all cursor-pointer ${
              role === 'PATIENT'
                ? 'bg-[#EEF5FF] border-[#2879E8] ring-2 ring-[#2879E8]/20'
                : 'bg-white border-[#DCE7F5] hover:border-[#A8C4E6]'
            }`}
          >
            <div className="flex items-center gap-2.5 font-bold text-sm text-[#07152E]">
              <HeartPulse size={18} className="text-[#2879E8]" />
              Patient Account
            </div>
            <p className="text-xs text-[#5C718C] mt-1">
              Manage records, verify OCR, and control doctor access.
            </p>
          </button>

          <button
            type="button"
            onClick={() => setRole('DOCTOR')}
            className={`p-4 rounded-2xl border text-left transition-all cursor-pointer ${
              role === 'DOCTOR'
                ? 'bg-[#07152E] text-white border-[#07152E] ring-2 ring-[#2879E8]/30'
                : 'bg-white border-[#DCE7F5] hover:border-[#A8C4E6]'
            }`}
          >
            <div className="flex items-center gap-2.5 font-bold text-sm">
              <Stethoscope
                size={18}
                className={role === 'DOCTOR' ? 'text-[#63C9F5]' : 'text-[#2879E8]'}
              />
              Doctor Account
            </div>
            <p
              className={`text-xs mt-1 ${
                role === 'DOCTOR' ? 'text-[#B8CBE4]' : 'text-[#5C718C]'
              }`}
            >
              Review consented patient records &amp; manage consultations.
            </p>
          </button>
        </div>

        {serverError && (
          <div
            className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700"
            role="alert"
          >
            {serverError}
          </div>
        )}

        {role === 'PATIENT' ? (
          <form
            onSubmit={patientForm.handleSubmit(onPatientSubmit)}
            className="space-y-4"
          >
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Input
                label="Full Name"
                placeholder="Aarav Kulkarni"
                error={patientForm.formState.errors.fullName?.message}
                {...patientForm.register('fullName')}
              />
              <Input
                label="Username"
                placeholder="aarav.k"
                error={patientForm.formState.errors.username?.message}
                {...patientForm.register('username')}
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Input
                label="Email Address"
                type="email"
                placeholder="aarav@example.com"
                error={patientForm.formState.errors.email?.message}
                {...patientForm.register('email')}
              />
              <Input
                label="Password"
                type="password"
                placeholder="Min 8 characters"
                error={patientForm.formState.errors.password?.message}
                {...patientForm.register('password')}
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Input
                label="Date of Birth"
                type="date"
                error={patientForm.formState.errors.dateOfBirth?.message}
                {...patientForm.register('dateOfBirth')}
              />
              <Input
                label="Contact Number"
                type="tel"
                placeholder="+91 98230 45120"
                error={patientForm.formState.errors.contactNumber?.message}
                {...patientForm.register('contactNumber')}
              />
            </div>

            <Button
              type="submit"
              className="w-full"
              size="lg"
              isLoading={isLoading}
            >
              Create Patient Account
            </Button>
          </form>
        ) : (
          <form
            onSubmit={doctorForm.handleSubmit(onDoctorSubmit)}
            className="space-y-4"
          >
            <div className="p-3.5 rounded-xl bg-[#EEF5FF] border border-[#C9DDF8] flex items-start gap-2.5 text-xs text-[#193B6B]">
              <BadgeCheck size={16} className="text-[#2879E8] shrink-0 mt-0.5" />
              <span>
                Doctor accounts start with <strong>PENDING</strong> verification
                status until your medical registration number is verified by the
                backend service.
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Input
                label="Full Name"
                placeholder="Dr. Ananya Deshmukh"
                error={doctorForm.formState.errors.fullName?.message}
                {...doctorForm.register('fullName')}
              />
              <Input
                label="Username"
                placeholder="dr.ananya"
                error={doctorForm.formState.errors.username?.message}
                {...doctorForm.register('username')}
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Input
                label="Email Address"
                type="email"
                placeholder="ananya@clinic.org"
                error={doctorForm.formState.errors.email?.message}
                {...doctorForm.register('email')}
              />
              <Input
                label="Password"
                type="password"
                placeholder="Min 8 characters"
                error={doctorForm.formState.errors.password?.message}
                {...doctorForm.register('password')}
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Input
                label="Medical Registration Number"
                placeholder="MMC-2018-04912"
                error={
                  doctorForm.formState.errors.medicalRegistrationNumber?.message
                }
                {...doctorForm.register('medicalRegistrationNumber')}
              />
              <Input
                label="Speciality"
                placeholder="Internal Medicine"
                error={doctorForm.formState.errors.speciality?.message}
                {...doctorForm.register('speciality')}
              />
            </div>

            <Input
              label="Hospital or Clinic"
              placeholder="Sahyadri Multispeciality Clinic, Pune"
              error={doctorForm.formState.errors.hospitalOrClinic?.message}
              {...doctorForm.register('hospitalOrClinic')}
            />

            <Button
              type="submit"
              variant="secondary"
              className="w-full"
              size="lg"
              isLoading={isLoading}
            >
              Register Doctor Account
            </Button>
          </form>
        )}
      </div>
    </div>
  );
}
