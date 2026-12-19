import { AlertTriangle, RotateCcw } from 'lucide-react';
import { Button } from '../ui/Button';

interface ErrorStateProps {
  title?: string;
  message: string;
  onRetry?: () => void;
}

export function ErrorState({
  title = 'Unable to load data',
  message,
  onRetry,
}: ErrorStateProps) {
  return (
    <div
      className="rounded-2xl border border-red-200 bg-red-50/70 p-6 sm:p-8 text-center"
      role="alert"
    >
      <div className="mx-auto w-11 h-11 rounded-xl bg-red-100 text-red-600 flex items-center justify-center mb-3">
        <AlertTriangle size={20} />
      </div>
      <h3 className="text-base font-bold text-red-950">{title}</h3>
      <p className="text-sm text-red-700 mt-1 max-w-md mx-auto">{message}</p>
      {onRetry && (
        <div className="mt-4 flex justify-center">
          <Button
            variant="outline"
            size="sm"
            onClick={onRetry}
            leftIcon={<RotateCcw size={14} />}
          >
            Try Again
          </Button>
        </div>
      )}
    </div>
  );
}
