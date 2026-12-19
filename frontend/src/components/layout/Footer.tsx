import { Link } from 'react-router-dom';
import { ShieldCheck } from 'lucide-react';

export function Footer() {
  return (
    <footer className="bg-[#061126] text-white border-t border-white/10">
      <div className="max-w-7xl mx-auto px-5 sm:px-8 py-12 grid grid-cols-1 md:grid-cols-4 gap-8">
        <div className="md:col-span-2 space-y-3">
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
          <p className="text-sm text-[#9AB3D4] max-w-md leading-relaxed">
            Thoughtful healthcare technology uniting medical documents, human-verified OCR,
            evidence-backed medicine safety, and consent-first patient-doctor collaboration.
          </p>
          <div className="inline-flex items-center gap-2 text-xs text-[#63C9F5]">
            <ShieldCheck size={15} />
            <span>Patient-controlled consent • No silent record access</span>
          </div>
        </div>

        <div>
          <h3 className="text-xs font-bold uppercase tracking-widest text-[#63C9F5] mb-3">
            Platform
          </h3>
          <ul className="space-y-2 text-sm text-[#B4C9E4]">
            <li>
              <a href="#about" className="hover:text-white transition-colors">
                About VEYRA
              </a>
            </li>
            <li>
              <a href="#how-it-works" className="hover:text-white transition-colors">
                How It Works
              </a>
            </li>
            <li>
              <a href="#capabilities" className="hover:text-white transition-colors">
                Capabilities
              </a>
            </li>
            <li>
              <a href="#security" className="hover:text-white transition-colors">
                Security &amp; Consent
              </a>
            </li>
          </ul>
        </div>

        <div>
          <h3 className="text-xs font-bold uppercase tracking-widest text-[#63C9F5] mb-3">
            Portals
          </h3>
          <ul className="space-y-2 text-sm text-[#B4C9E4]">
            <li>
              <Link to="/login?role=PATIENT" className="hover:text-white transition-colors">
                Patient Sign In
              </Link>
            </li>
            <li>
              <Link to="/login?role=DOCTOR" className="hover:text-white transition-colors">
                Doctor Sign In
              </Link>
            </li>
            <li>
              <Link to="/register" className="hover:text-white transition-colors">
                Create Account
              </Link>
            </li>
          </ul>
        </div>
      </div>

      <div className="border-t border-white/10 py-5 px-5 sm:px-8">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-[#7E99BC]">
          <span>© 2026 VEYRA Healthcare Platform. All rights reserved.</span>
          <span>Informational &amp; workflow interface — not a substitute for clinical judgment.</span>
        </div>
      </div>
    </footer>
  );
}
