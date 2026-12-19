import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { ArrowLeft, CheckCircle2, Mail } from 'lucide-react';
import { authService } from '../../services/authService';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';

const schema = z.object({
  email: z.string().email('Enter a valid email address.'),
});

type Values = z.infer<typeof schema>;

export function ForgotPasswordPage() {
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<Values>({ resolver: zodResolver(schema) });

  const onSubmit = async (values: Values) => {
    setSubmitting(true);
    setErrorMessage(null);
    setStatusMessage(null);
    try {
      const res = await authService.requestPasswordReset(values.email);
      setStatusMessage(res.message);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : 'Unable to send reset request.'
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F4F8FF] flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-white rounded-3xl border border-[#DCE7F5] shadow-[0_20px_54px_rgba(7,21,46,0.08)] p-7 sm:p-8 space-y-5">
        <Link
          to="/login"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#5C718C] hover:text-[#1559C5]"
        >
          <ArrowLeft size={14} />
          Back to Sign In
        </Link>

        <div>
          <h1 className="text-2xl font-bold text-[#07152E]">Reset password</h1>
          <p className="text-sm text-[#5C718C] mt-1">
            Enter your account email and we’ll send password reset instructions.
          </p>
        </div>

        {statusMessage && (
          <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 flex items-start gap-2">
            <CheckCircle2 size={16} className="shrink-0 mt-0.5" />
            <span>{statusMessage}</span>
          </div>
        )}

        {errorMessage && (
          <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700">
            {errorMessage}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <Input
            label="Email Address"
            type="email"
            placeholder="you@example.com"
            leftIcon={<Mail size={16} />}
            error={errors.email?.message}
            {...register('email')}
          />

          <Button
            type="submit"
            className="w-full"
            size="lg"
            isLoading={submitting}
          >
            Send Reset Link
          </Button>
        </form>
      </div>
    </div>
  );
}
