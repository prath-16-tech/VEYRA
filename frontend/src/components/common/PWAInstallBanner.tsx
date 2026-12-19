import { useEffect, useState } from 'react';
import { Download, X } from 'lucide-react';

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>;
}

export function PWAInstallBanner() {
  const [deferredPrompt, setDeferredPrompt] =
    useState<BeforeInstallPromptEvent | null>(null);
  const [dismissed, setDismissed] = useState(false);

  useEffect(() => {
    const handler = (e: Event) => {
      e.preventDefault();
      setDeferredPrompt(e as BeforeInstallPromptEvent);
    };
    window.addEventListener('beforeinstallprompt', handler);
    return () => window.removeEventListener('beforeinstallprompt', handler);
  }, []);

  if (!deferredPrompt || dismissed) return null;

  const handleInstall = async () => {
    await deferredPrompt.prompt();
    const result = await deferredPrompt.userChoice;
    if (result.outcome === 'accepted') {
      setDeferredPrompt(null);
    }
  };

  return (
    <div className="fixed bottom-24 left-4 sm:left-6 z-40 max-w-xs rounded-2xl bg-[#07152E] text-white p-4 border border-[#244880] shadow-[0_20px_50px_rgba(7,21,46,0.38)] flex items-start gap-3">
      <img
        src="/veyra-icon.png"
        alt="VEYRA"
        className="w-10 h-10 rounded-xl shrink-0 bg-white/10 p-1"
      />
      <div className="flex-1 min-w-0">
        <p className="text-xs font-bold tracking-wide">Install VEYRA App</p>
        <p className="text-[11px] text-[#A8C4E6] mt-0.5 leading-snug">
          Quick offline-ready access on desktop &amp; mobile.
        </p>
        <button
          type="button"
          onClick={handleInstall}
          className="mt-2.5 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#2879E8] hover:bg-[#3A8BFF] text-white text-xs font-semibold transition-colors cursor-pointer"
        >
          <Download size={13} />
          Install
        </button>
      </div>
      <button
        type="button"
        onClick={() => setDismissed(true)}
        aria-label="Dismiss install prompt"
        className="p-1 rounded-lg text-[#92B1D8] hover:text-white hover:bg-white/10 cursor-pointer"
      >
        <X size={14} />
      </button>
    </div>
  );
}
