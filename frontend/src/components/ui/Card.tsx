import type { HTMLAttributes, ReactNode } from 'react';

interface CardProps extends HTMLAttributes<HTMLDivElement> {
  children: ReactNode;
  variant?: 'default' | 'elevated' | 'navy' | 'ice';
  padding?: 'none' | 'sm' | 'md' | 'lg';
}

const VARIANT_MAP = {
  default: 'bg-white border border-[#DCE7F5] shadow-[0_8px_24px_rgba(10,34,72,0.04)]',
  elevated:
    'bg-white border border-[#D4E3F5] shadow-[0_18px_46px_rgba(10,34,72,0.08)]',
  navy: 'bg-gradient-to-br from-[#07152E] via-[#0B2042] to-[#123368] text-white border border-[#1E3D70] shadow-[0_20px_50px_rgba(7,21,46,0.28)]',
  ice: 'bg-gradient-to-br from-[#EDF5FF] to-[#F7FAFF] border border-[#CFE1F7]',
};

const PAD_MAP = {
  none: '',
  sm: 'p-4',
  md: 'p-5 sm:p-6',
  lg: 'p-6 sm:p-8',
};

export function Card({
  children,
  variant = 'default',
  padding = 'md',
  className = '',
  ...rest
}: CardProps) {
  return (
    <div
      className={`rounded-2xl transition-all duration-200 ${VARIANT_MAP[variant]} ${PAD_MAP[padding]} ${className}`}
      {...rest}
    >
      {children}
    </div>
  );
}
