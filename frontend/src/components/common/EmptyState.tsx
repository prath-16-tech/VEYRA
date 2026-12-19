import type { ReactNode } from 'react';
import { Inbox } from 'lucide-react';

interface EmptyStateProps {
  title: string;
  description: string;
  icon?: ReactNode;
  action?: ReactNode;
}

export function EmptyState({
  title,
  description,
  icon,
  action,
}: EmptyStateProps) {
  return (
    <div className="rounded-2xl border border-dashed border-[#C7D9EF] bg-white/80 p-8 sm:p-10 text-center">
      <div className="mx-auto w-12 h-12 rounded-2xl bg-[#EAF2FF] text-[#2879E8] flex items-center justify-center mb-3">
        {icon ?? <Inbox size={22} />}
      </div>
      <h3 className="text-base font-bold text-[#0F2544]">{title}</h3>
      <p className="text-sm text-[#5C718C] max-w-md mx-auto mt-1.5 leading-relaxed">
        {description}
      </p>
      {action && <div className="mt-5 flex justify-center">{action}</div>}
    </div>
  );
}
