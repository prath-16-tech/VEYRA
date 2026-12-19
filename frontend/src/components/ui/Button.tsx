import type { ButtonHTMLAttributes, ReactNode } from 'react';

type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'outline';
type ButtonSize = 'sm' | 'md' | 'lg';

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  isLoading?: boolean;
  leftIcon?: ReactNode;
  rightIcon?: ReactNode;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    'bg-gradient-to-r from-[#1559C5] to-[#2879E8] text-white shadow-[0_10px_24px_rgba(40,121,232,0.24)] hover:shadow-[0_14px_30px_rgba(40,121,232,0.34)] hover:-translate-y-0.5 border border-transparent',
  secondary:
    'bg-[#07152E] text-white hover:bg-[#102A52] shadow-[0_8px_20px_rgba(7,21,46,0.18)] hover:-translate-y-0.5 border border-[#1B3A6B]',
  outline:
    'bg-white text-[#0F2544] border border-[#CFE0F5] hover:border-[#2879E8] hover:text-[#1559C5] hover:bg-[#F5F9FF]',
  ghost:
    'bg-transparent text-[#445C7A] hover:bg-[#EAF2FC] hover:text-[#07152E] border border-transparent',
  danger:
    'bg-[#DC2626] text-white hover:bg-[#B91C1C] shadow-sm border border-transparent',
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: 'h-9 px-3.5 text-xs rounded-lg gap-1.5',
  md: 'h-11 px-5 text-sm rounded-xl gap-2',
  lg: 'h-12 px-6 text-sm rounded-xl gap-2.5',
};

export function Button({
  variant = 'primary',
  size = 'md',
  isLoading = false,
  leftIcon,
  rightIcon,
  className = '',
  disabled,
  children,
  ...rest
}: ButtonProps) {
  return (
    <button
      disabled={disabled || isLoading}
      className={`inline-flex items-center justify-center font-semibold transition-all duration-200 cursor-pointer disabled:opacity-55 disabled:cursor-not-allowed disabled:transform-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#2879E8] ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${className}`}
      {...rest}
    >
      {isLoading ? (
        <span className="h-4 w-4 rounded-full border-2 border-current border-t-transparent animate-spin" />
      ) : (
        leftIcon
      )}
      <span>{children}</span>
      {!isLoading && rightIcon}
    </button>
  );
}
