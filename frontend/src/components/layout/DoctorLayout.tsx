import { Outlet } from 'react-router-dom';
import {
  ClipboardList,
  FolderHeart,
  LayoutDashboard,
  Pill,
  Settings,
  ShieldAlert,
  Users,
} from 'lucide-react';
import { Sidebar, type NavItem } from './Sidebar';
import { MobileNavigation } from './MobileNavigation';
import { USE_MOCK_API } from '../../services/apiClient';

const DOCTOR_NAV_ITEMS: NavItem[] = [
  { to: '/doctor/dashboard', label: 'Overview', icon: LayoutDashboard },
  { to: '/doctor/patients', label: 'My Patients', icon: Users },
  { to: '/doctor/records', label: 'Patient Records', icon: FolderHeart },
  { to: '/doctor/prescriptions', label: 'Prescriptions', icon: Pill },
  { to: '/doctor/safety', label: 'Medicine Safety', icon: ShieldAlert },
  { to: '/doctor/consultations', label: 'Consultations', icon: ClipboardList },
  { to: '/doctor/settings', label: 'Profile & Settings', icon: Settings },
];

export function DoctorLayout() {
  return (
    <div className="min-h-screen bg-[#F4F8FF] text-[#0F2544]">
      <Sidebar portalLabel="Doctor" items={DOCTOR_NAV_ITEMS} />
      <MobileNavigation portalLabel="Doctor" items={DOCTOR_NAV_ITEMS} />
      <main className="veyra-page-enter relative z-0 lg:pl-72 min-h-screen">
        {USE_MOCK_API && <div className="mb-2 mx-4 mt-3 rounded-lg bg-amber-100 border border-amber-300 px-3 py-1.5 text-center text-[11px] font-extrabold tracking-widest text-amber-900">DEMO • SYNTHETIC PATIENT DATA • HEALTHCARE PROTOTYPE</div>}
        <div className="max-w-6xl mx-auto px-4 sm:px-8 py-6 sm:py-8 pb-24">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
