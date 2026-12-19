import { useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import { LogOut, Menu, X } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import type { NavItem } from './Sidebar';

interface MobileNavigationProps {
  portalLabel: string;
  items: NavItem[];
}

export function MobileNavigation({ portalLabel, items }: MobileNavigationProps) {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    setDrawerOpen(false);
    logout();
    navigate('/');
  };

  return (
    <>
      {/* Top Bar */}
      <header className="lg:hidden sticky top-0 z-40 h-16 px-4 bg-[#07152E] text-white border-b border-[#17325C] flex items-center justify-between">
        <Link
          to="/"
          className="inline-flex items-center gap-2.5 font-display text-base font-extrabold tracking-[1.5px]"
        >
          <img
            src="/veyra-icon.png"
            alt="VEYRA"
            className="w-8 h-8 rounded-lg bg-white/10 p-0.5"
          />
          <span>VEYRA</span>
          <span className="px-2 py-0.5 rounded bg-[#14356B] text-[#63C9F5] text-[10px] font-bold uppercase">
            {portalLabel}
          </span>
        </Link>

        <button
          type="button"
          onClick={() => setDrawerOpen((o) => !o)}
          aria-label="Toggle navigation drawer"
          className="p-2 rounded-xl hover:bg-white/10 transition-colors cursor-pointer"
        >
          {drawerOpen ? <X size={21} /> : <Menu size={21} />}
        </button>
      </header>

      {/* Slide Drawer */}
      {drawerOpen && (
        <div
          className="lg:hidden fixed inset-0 z-50 bg-[#07152E]/60 backdrop-blur-sm"
          onClick={() => setDrawerOpen(false)}
        >
          <div
            className="w-72 max-w-[85vw] h-full bg-[#07152E] text-white p-5 flex flex-col justify-between"
            onClick={(e) => e.stopPropagation()}
          >
            <div>
              <div className="flex items-center justify-between pb-4 border-b border-white/10">
                <span className="font-display font-bold tracking-wider">
                  {portalLabel} Portal
                </span>
                <button
                  type="button"
                  onClick={() => setDrawerOpen(false)}
                  className="p-1.5 rounded-lg text-[#9AB4D6] hover:text-white cursor-pointer"
                >
                  <X size={18} />
                </button>
              </div>

              <nav className="mt-4 space-y-1">
                {items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      onClick={() => setDrawerOpen(false)}
                      className={({ isActive }) =>
                        `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium ${
                          isActive
                            ? 'bg-[#2879E8] text-white'
                            : 'text-[#B2C7E2] hover:bg-white/10'
                        }`
                      }
                    >
                      <Icon size={17} />
                      <span>{item.label}</span>
                    </NavLink>
                  );
                })}
              </nav>
            </div>

            <div className="pt-4 border-t border-white/10 flex items-center justify-between">
              <div className="min-w-0">
                <p className="text-sm font-semibold truncate">
                  {user?.fullName}
                </p>
                <p className="text-xs text-[#8DA9CE] truncate">{user?.email}</p>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                className="p-2 rounded-xl text-[#9AB4D6] hover:text-white hover:bg-white/10 cursor-pointer"
                aria-label="Sign out"
              >
                <LogOut size={18} />
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
