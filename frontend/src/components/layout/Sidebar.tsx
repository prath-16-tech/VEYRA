import type { ComponentType } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import { LogOut, ShieldCheck } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';

export interface NavItem {
  to: string;
  label: string;
  icon: ComponentType<{ size?: number; className?: string }>;
}

interface SidebarProps {
  portalLabel: string;
  items: NavItem[];
}

export function Sidebar({ portalLabel, items }: SidebarProps) {
  const { user, logout, isMockSession } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/');
  };

  return (
    <aside className="hidden lg:flex lg:flex-col lg:w-72 lg:fixed lg:inset-y-0 z-50 bg-[#07152E] text-white border-r border-[#17325C]">
      {/* Brand */}
      <div className="px-6 h-20 flex items-center justify-between border-b border-white/10">
        <Link
          to="/"
          className="inline-flex items-center gap-3 font-display text-lg font-extrabold tracking-[2px]"
        >
          <img
            src="/veyra-icon.png"
            alt="VEYRA"
            className="w-9 h-9 rounded-xl bg-white/10 p-1"
          />
          VEYRA
        </Link>
        <span className="px-2.5 py-1 rounded-lg bg-[#123163] text-[#63C9F5] text-[10px] font-bold uppercase tracking-wider">
          {portalLabel}
        </span>
      </div>

      {/* Nav Links */}
      <nav className="flex-1 px-4 py-5 space-y-1.5 overflow-y-auto" aria-label={`${portalLabel} navigation`}>
        {items.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all ${
                  isActive
                    ? 'bg-gradient-to-r from-[#1760CE] to-[#2879E8] text-white shadow-[0_8px_20px_rgba(40,121,232,0.28)]'
                    : 'text-[#B2C7E2] hover:bg-white/8 hover:text-white'
                }`
              }
            >
              <Icon size={18} />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </nav>

      {/* Footer / Profile Summary */}
      <div className="p-4 border-t border-white/10 space-y-3">
        {isMockSession && (
          <div className="flex items-center gap-2 px-3 py-2 rounded-xl bg-[#0E2449] border border-[#1E437A] text-[11px] text-[#8ACCF5]">
            <ShieldCheck size={14} className="shrink-0" />
            <span>Demo / Mock API Session</span>
          </div>
        )}

        <div className="flex items-center justify-between gap-2 px-2">
          <div className="min-w-0">
            <p className="text-sm font-semibold text-white truncate">
              {user?.fullName ?? 'VEYRA User'}
            </p>
            <p className="text-xs text-[#8DA9CE] truncate">{user?.email}</p>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            title="Sign out"
            aria-label="Sign out"
            className="p-2 rounded-xl text-[#9AB4D6] hover:text-white hover:bg-white/10 transition-colors cursor-pointer shrink-0"
          >
            <LogOut size={17} />
          </button>
        </div>
      </div>
    </aside>
  );
}
