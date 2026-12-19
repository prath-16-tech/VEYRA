import { forwardRef, type InputHTMLAttributes, type ReactNode } from 'react';

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
  hint?: string;
  leftIcon?: ReactNode;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(
  ({ label, error, hint, leftIcon, className = '', id, ...rest }, ref) => {
    const inputId = id ?? rest.name;
    return (
      <div className="w-full">
        {label && (
          <label
            htmlFor={inputId}
            className="block text-xs font-semibold uppercase tracking-wider text-[#334E6F] mb-1.5"
          >
            {label}
          </label>
        )}
        <div className="relative">
          {leftIcon && (
            <span className="absolute left-3.5 top-1/2 -translate-y-1/2 text-[#6B84A3] pointer-events-none">
              {leftIcon}
            </span>
          )}
          <input
            ref={ref}
            id={inputId}
            className={`w-full h-11 rounded-xl border bg-white text-sm text-[#0F2544] placeholder:text-[#8CA2BD] transition-colors focus:outline-none focus:ring-2 focus:ring-[#2879E8]/25 focus:border-[#2879E8] ${
              leftIcon ? 'pl-10 pr-3.5' : 'px-3.5'
            } ${
              error
                ? 'border-red-400 focus:border-red-500 focus:ring-red-200'
                : 'border-[#D3E1F2]'
            } ${className}`}
            {...rest}
          />
        </div>
        {error && <p className="mt-1.5 text-xs text-red-600">{error}</p>}
        {!error && hint && (
          <p className="mt-1.5 text-xs text-[#6B84A3]">{hint}</p>
        )}
      </div>
    );
  }
);

Input.displayName = 'Input';
