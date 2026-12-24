import { Outlet } from 'react-router-dom';
import {
  Activity,
  FileText,
  HeartPulse,
  LayoutDashboard,
  Pill,
  Settings,
  ShieldAlert,
  Sparkles,
  UploadCloud,
} from 'lucide-react';
import { Sidebar, type NavItem } from './Sidebar';
import { MobileNavigation } from './MobileNavigation';
import { USE_MOCK_API } from '../../services/apiClient';

const PATIENT_NAV_ITEMS: NavItem[] = [
  { to: '/patient/dashboard', label: 'Overview', icon: LayoutDashboard },
  { to: '/patient/upload', label: 'Upload Documents', icon: UploadCloud },
  { to: '/patient/prescriptions', label: 'My Prescriptions', icon: Pill },
  { to: '/patient/timeline', label: 'Medical Timeline', icon: Activity },
  { to: '/patient/safety', label: 'Medicine Safety', icon: ShieldAlert },
  { to: '/patient/summary', label: 'AI Health Summary', icon: Sparkles },
  { to: '/patient/healthpass', label: 'Emergency HealthPass', icon: HeartPulse },
  { to: '/patient/settings', label: 'Consent & Profile', icon: Settings },
];

// Keep FileText imported if needed in future; avoid unused import error
void FileText;

export function PatientLayout() {
  return (
    <div className="min-h-screen bg-[#F4F8FF] text-[#0F2544]">
      <Sidebar portalLabel="Patient" items={PATIENT_NAV_ITEMS} />
      <MobileNavigation portalLabel="Patient" items={PATIENT_NAV_ITEMS} />
      <main className="veyra-page-enter relative z-0 lg:pl-72 min-h-screen">
        {USE_MOCK_API && <div className="mb-2 mx-4 mt-3 rounded-lg bg-amber-100 border border-amber-300 px-3 py-1.5 text-center text-[11px] font-extrabold tracking-widest text-amber-900">DEMO • SYNTHETIC PATIENT DATA • HEALTHCARE PROTOTYPE</div>}
        <div className="max-w-6xl mx-auto px-4 sm:px-8 py-6 sm:py-8 pb-24">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
