import { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import {
  ArrowLeft,
  HeartPulse,
  Lock,
  Mail,
  ShieldCheck,
  Stethoscope,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { setAppMode, USE_MOCK_API } from '../../services/apiClient';
import type { UserRole } from '../../types';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';

const loginSchema = z.object({
  email: z.string().email('Enter a valid email address.'),
  password: z.string().min(6, 'Password must be at least 6 characters.'),
});

type LoginFormValues = z.infer<typeof loginSchema>;

export function LoginPage() {
  const [searchParams] = useSearchParams();
  const initialRole: UserRole =
    searchParams.get('role') === 'DOCTOR' ? 'DOCTOR' : 'PATIENT';

  const [role, setRole] = useState<UserRole>(initialRole);
  const [serverError, setServerError] = useState<string | null>(null);
  const { login, demoLogin, isLoading } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    const pendingRole = sessionStorage.getItem('veyra_demo_login_role') as UserRole | null;
    if (!pendingRole) return;
    sessionStorage.removeItem('veyra_demo_login_role');
    void demoLogin(pendingRole).then((user) => navigateByRole(user.role));
  }, []);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
  });

  const navigateByRole = (userRole: UserRole) => {
    navigate(
      userRole === 'DOCTOR' ? '/doctor/dashboard' : '/patient/dashboard',
      { replace: true }
    );
  };

  const onSubmit = async (values: LoginFormValues) => {
    setServerError(null);
    try {
      const user = await login({ ...values, role });
      navigateByRole(user.role);
    } catch (err) {
      setServerError(
        err instanceof Error ? err.message : 'Unable to sign in right now.'
      );
    }
  };

  const handleDemo = async (demoRole: UserRole) => {
    if (!USE_MOCK_API) {
      sessionStorage.setItem('veyra_demo_login_role', demoRole);
      setAppMode('demo');
      window.location.reload();
      return;
    }
    setServerError(null);
    try {
      const user = await demoLogin(demoRole);
      navigateByRole(user.role);
    } catch (err) {
      setServerError(
        err instanceof Error ? err.message : 'Demo login failed.'
      );
    }
  };

  return (
    <div className="min-h-screen grid grid-cols-1 lg:grid-cols-12 bg-[#F4F8FF]">
      {/* Left Brand Panel */}
      <div className="hidden lg:flex lg:col-span-5 bg-gradient-to-br from-[#061227] via-[#0A2044] to-[#133A76] text-white p-12 flex-col justify-between relative overflow-hidden">
        <div className="absolute inset-0 veyra-grid-dark opacity-50 pointer-events-none" />
        <div className="relative">
          <Link
            to="/"
            className="inline-flex items-center gap-3 font-display text-xl font-extrabold tracking-[2px]"
          >
            <img
              src="/veyra-icon.png"
              alt="VEYRA"
              className="w-10 h-10 rounded-xl bg-white/10 p-1"
            />
            VEYRA
          </Link>
        </div>

        <div className="relative space-y-5 max-w-md">
          <p className="text-xs font-bold uppercase tracking-[2px] text-[#63C9F5]">
            CONSENT-FIRST HEALTHCARE
          </p>
          <h1 className="font-display text-4xl font-bold leading-tight">
            Sign in to your connected care workspace.
          </h1>
          <p className="text-sm text-[#BDD1EA] leading-relaxed">
            Patients control every document, OCR verification, and doctor share.
            Doctors see only records explicitly authorised by the patient.
          </p>
        </div>

        <div className="relative flex items-center gap-2 text-xs text-[#9BB6D9]">
          <ShieldCheck size={16} className="text-[#63C9F5]" />
            <span>Healthcare prototype • {USE_MOCK_API ? 'DEMO MODE • Synthetic data' : 'REAL MODE • PostgreSQL-backed'}</span>
        </div>
      </div>

      {/* Right Form Panel */}
      <div className="lg:col-span-7 flex items-center justify-center p-5 sm:p-10">
        <div className="w-full max-w-md space-y-6">
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#5C718C] hover:text-[#1559C5]"
          >
            <ArrowLeft size={14} />
            Back to VEYRA Home
          </Link>

          <div>
            <h2 className="text-2xl sm:text-3xl font-bold text-[#07152E]">
              Welcome back
            </h2>
            <p className="text-sm text-[#5C718C] mt-1">
              Choose your portal role and sign in to continue.
            </p>
          </div>

          {/* Role Toggle */}
          <div className="grid grid-cols-2 gap-2.5 p-1.5 rounded-2xl bg-[#E8F0FC] border border-[#D4E2F5]">
            <button
              type="button"
              onClick={() => setRole('PATIENT')}
              className={`flex items-center justify-center gap-2 py-2.5 rounded-xl text-sm font-semibold transition-all cursor-pointer ${
                role === 'PATIENT'
                  ? 'bg-white text-[#07152E] shadow-sm'
                  : 'text-[#5C718C] hover:text-[#07152E]'
              }`}
            >
              <HeartPulse size={16} className="text-[#2879E8]" />
              Patient
            </button>
            <button
              type="button"
              onClick={() => setRole('DOCTOR')}
              className={`flex items-center justify-center gap-2 py-2.5 rounded-xl text-sm font-semibold transition-all cursor-pointer ${
                role === 'DOCTOR'
                  ? 'bg-[#07152E] text-white shadow-sm'
                  : 'text-[#5C718C] hover:text-[#07152E]'
              }`}
            >
              <Stethoscope size={16} className="text-[#55C8FF]" />
              Doctor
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

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <Input
              label="Email Address"
              type="email"
              placeholder={
                role === 'DOCTOR'
                  ? 'ananya.deshmukh@veyra.health'
                  : 'aarav.kulkarni@example.com'
              }
              leftIcon={<Mail size={16} />}
              error={errors.email?.message}
              {...register('email')}
            />

            <Input
              label="Password"
              type="password"
              placeholder="Enter your password"
              leftIcon={<Lock size={16} />}
              error={errors.password?.message}
              {...register('password')}
            />

            <div className="flex items-center justify-between text-xs">
              <span className="text-[#6B84A3]">
                Role: <strong className="text-[#0F2544]">{role}</strong>
              </span>
              <Link
                to="/forgot-password"
                className="font-semibold text-[#2879E8] hover:underline"
              >
                Forgot password?
              </Link>
            </div>

            <Button
              type="submit"
              className="w-full"
              size="lg"
              isLoading={isLoading}
            >
              Sign In as {role === 'DOCTOR' ? 'Doctor' : 'Patient'}
            </Button>
          </form>

          {/* Hackathon Quick Demo Bar */}
          <div className="pt-4 border-t border-[#DCE7F5] space-y-2.5">
            <p className="text-[11px] font-bold uppercase tracking-wider text-[#6B84A3] text-center">
              Quick Demo Access (No Password Saved)
            </p>
            <div className="grid grid-cols-2 gap-2.5">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void handleDemo('PATIENT')}
                disabled={isLoading}
              >
                Demo Patient
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void handleDemo('DOCTOR')}
                disabled={isLoading}
              >
                Demo Doctor
              </Button>
            </div>
          </div>

          <p className="text-center text-sm text-[#5C718C]">
            New to VEYRA?{' '}
            <Link
              to={`/register?role=${role}`}
              className="font-semibold text-[#1559C5] hover:underline"
            >
              Create an account
            </Link>
          </p>
          <button type="button" className="block mx-auto text-xs font-semibold text-[#2879E8] hover:underline" onClick={() => { setAppMode(USE_MOCK_API ? 'real' : 'demo'); window.location.reload(); }}>
            Switch to {USE_MOCK_API ? 'Real' : 'Demo'} Mode
          </button>
        </div>
      </div>
    </div>
  );
}
