import type { ReactNode } from 'react';

type BadgeTone = 'blue' | 'cyan' | 'navy' | 'green' | 'amber' | 'red' | 'slate';

const TONE_MAP: Record<BadgeTone, string> = {
  blue: 'bg-[#E8F2FF] text-[#1559C5] border-[#C5DEFF]',
  cyan: 'bg-[#E6F8FF] text-[#026AA2] border-[#B6E8FF]',
  navy: 'bg-[#07152E] text-white border-[#1B3A6B]',
  green: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  amber: 'bg-amber-50 text-amber-800 border-amber-200',
  red: 'bg-red-50 text-red-700 border-red-200',
  slate: 'bg-slate-100 text-slate-700 border-slate-200',
};

export function Badge({
  tone = 'blue',
  children,
  className = '',
}: {
  tone?: BadgeTone;
  children: ReactNode;
  className?: string;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-semibold border ${TONE_MAP[tone]} ${className}`}
    >
      {children}
    </span>
  );
}
