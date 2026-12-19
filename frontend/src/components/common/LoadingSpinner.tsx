export function LoadingSpinner({
  label = 'Loading...',
  fullPage = false,
}: {
  label?: string;
  fullPage?: boolean;
}) {
  return (
    <div
      className={`flex flex-col items-center justify-center gap-3 ${
        fullPage ? 'min-h-[320px]' : 'py-10'
      }`}
      role="status"
      aria-live="polite"
    >
      <div className="relative w-10 h-10">
        <div className="absolute inset-0 rounded-full border-3 border-[#DCE7F5]" />
        <div className="absolute inset-0 rounded-full border-3 border-[#2879E8] border-t-transparent animate-spin" />
      </div>
      <p className="text-xs font-medium text-[#5C718C]">{label}</p>
    </div>
  );
}
