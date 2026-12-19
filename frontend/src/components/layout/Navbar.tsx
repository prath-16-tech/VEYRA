import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight, Menu, X } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';

export function Navbar() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const { isAuthenticated, user } = useAuth();
  const navigate = useNavigate();

  const handlePortalRedirect = () => {
    setMobileOpen(false);
    if (!isAuthenticated || !user) {
      navigate('/login');
      return;
    }
    navigate(
      user.role === 'DOCTOR' ? '/doctor/dashboard' : '/patient/dashboard'
    );
  };

  return (
    <header className="sticky top-0 z-50 w-full bg-[#07152E]/90 backdrop-blur-xl border-b border-white/10">
      <div className="max-w-7xl mx-auto px-5 sm:px-8 h-20 flex items-center justify-between gap-6">
        <Link
          to="/"
          className="inline-flex items-center gap-3 font-display text-xl font-extrabold tracking-[2px] text-white"
        >
          <img
            src="/veyra-icon.png"
            alt="VEYRA logo"
            className="w-10 h-10 rounded-xl object-contain bg-white/5 p-1 border border-white/10"
          />
          <span>VEYRA</span>
        </Link>

        <nav
          className="hidden md:flex items-center gap-8 text-sm font-medium text-[#B8CBE4]"
          aria-label="Primary navigation"
        >
          <a href="#about" className="hover:text-[#63C9F5] transition-colors">
            About
          </a>
          <a href="#how-it-works" className="hover:text-[#63C9F5] transition-colors">
            How It Works
          </a>
          <a href="#capabilities" className="hover:text-[#63C9F5] transition-colors">
            Capabilities
          </a>
          <a href="#portals" className="hover:text-[#63C9F5] transition-colors">
            Portals
          </a>
          <a href="#security" className="hover:text-[#63C9F5] transition-colors">
            Security &amp; Consent
          </a>
        </nav>

        <div className="hidden md:flex items-center gap-3">
          {!isAuthenticated ? (
            <>
              <Link
                to="/login"
                className="px-4 py-2.5 text-sm font-semibold text-[#D6E4F7] hover:text-white transition-colors"
              >
                Sign In
              </Link>
              <Link
                to="/register"
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-[#1760CE] to-[#2879E8] hover:from-[#1D6CE0] hover:to-[#3A8BFF] text-white text-sm font-semibold shadow-[0_10px_25px_rgba(40,121,232,0.3)] transition-all hover:-translate-y-0.5"
              >
                Get Started
                <ArrowRight size={15} />
              </Link>
            </>
          ) : (
            <button
              type="button"
              onClick={handlePortalRedirect}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-[#1760CE] to-[#2879E8] text-white text-sm font-semibold shadow-[0_10px_25px_rgba(40,121,232,0.3)] cursor-pointer"
            >
              Open {user?.role === 'DOCTOR' ? 'Doctor' : 'Patient'} Portal
              <ArrowRight size={15} />
            </button>
          )}
        </div>

        <button
          type="button"
          onClick={() => setMobileOpen((o) => !o)}
          aria-label={mobileOpen ? 'Close menu' : 'Open menu'}
          className="md:hidden p-2 rounded-xl text-white hover:bg-white/10 transition-colors cursor-pointer"
        >
          {mobileOpen ? <X size={22} /> : <Menu size={22} />}
        </button>
      </div>

      {mobileOpen && (
        <div className="md:hidden bg-[#07152E] border-t border-white/10 px-6 py-5 space-y-4">
          <div className="flex flex-col gap-3 text-sm font-medium text-[#C8DAF0]">
            <a href="#about" onClick={() => setMobileOpen(false)}>
              About
            </a>
            <a href="#how-it-works" onClick={() => setMobileOpen(false)}>
              How It Works
            </a>
            <a href="#capabilities" onClick={() => setMobileOpen(false)}>
              Capabilities
            </a>
            <a href="#portals" onClick={() => setMobileOpen(false)}>
              Portals
            </a>
            <a href="#security" onClick={() => setMobileOpen(false)}>
              Security &amp; Consent
            </a>
          </div>
          <div className="pt-3 border-t border-white/10 flex flex-col gap-2.5">
            {!isAuthenticated ? (
              <>
                <Link
                  to="/login"
                  onClick={() => setMobileOpen(false)}
                  className="w-full py-2.5 text-center rounded-xl border border-white/20 text-white text-sm font-semibold"
                >
                  Sign In
                </Link>
                <Link
                  to="/register"
                  onClick={() => setMobileOpen(false)}
                  className="w-full py-2.5 text-center rounded-xl bg-[#2879E8] text-white text-sm font-semibold"
                >
                  Get Started
                </Link>
              </>
            ) : (
              <button
                type="button"
                onClick={handlePortalRedirect}
                className="w-full py-2.5 text-center rounded-xl bg-[#2879E8] text-white text-sm font-semibold cursor-pointer"
              >
                Open Portal
              </button>
            )}
          </div>
        </div>
      )}
    </header>
  );
}
