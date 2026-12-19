import { useEffect, useRef } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import {
  Activity,
  ArrowRight,
  CheckCircle2,
  Clock,
  FileCheck2,
  FileText,
  HeartPulse,
  Lock,
  ScanLine,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Stethoscope,
  UploadCloud,
  UserCheck,
} from 'lucide-react';
import { Navbar } from '../../components/layout/Navbar';
import { Footer } from '../../components/layout/Footer';
import { useSmoothScroll } from '../../hooks/useSmoothScroll';
import './LandingPage.css';

gsap.registerPlugin(ScrollTrigger);

const HOW_IT_WORKS_STEPS = [
  {
    step: '01',
    title: 'Upload Any Record',
    desc: 'Add prescriptions, lab panels, or discharge summaries via PDF, image, or mobile camera.',
    icon: UploadCloud,
  },
  {
    step: '02',
    title: 'Human-Verified OCR',
    desc: 'AI extracts medicines and lab values, while uncertain fields stay pending until you confirm.',
    icon: ScanLine,
  },
  {
    step: '03',
    title: 'Evidence-Backed Safety',
    desc: 'Backend safety checks surface duplicate ingredients, documented interactions, and allergy flags.',
    icon: ShieldAlert,
  },
  {
    step: '04',
    title: 'Consent-First Sharing',
    desc: 'Grant doctors time-bound access to exact record categories—and revoke in one click anytime.',
    icon: UserCheck,
  },
];

const CAPABILITIES = [
  {
    title: 'Structured Medical Timeline',
    desc: 'Chronological view uniting verified prescriptions, lab reports, and clinical consultations.',
    icon: Activity,
  },
  {
    title: 'OCR Confidence Transparency',
    desc: 'Every extracted dosage and lab unit displays confidence scores and highlights uncertain text.',
    icon: FileCheck2,
  },
  {
    title: 'Medicine Safety Intelligence',
    desc: 'Clear severity badges, involved drugs, and clinical evidence sources—never invented on the client.',
    icon: ShieldCheck,
  },
  {
    title: 'Bilingual AI Health Summary',
    desc: 'Concise English & Hindi summaries linked directly to source documents for clarity.',
    icon: Sparkles,
  },
  {
    title: 'Emergency HealthPass',
    desc: 'Quick-access allergies, blood group, conditions, and emergency contact with explicit consent.',
    icon: HeartPulse,
  },
  {
    title: 'Time-Bound Doctor Access',
    desc: 'Granular category permissions, automatic expiry dates, and a complete patient access audit log.',
    icon: Lock,
  },
];

export function LandingPage() {
  useSmoothScroll();
  const rootRef = useRef<HTMLDivElement | null>(null);
  const navigate = useNavigate();

  useEffect(() => {
    const prefersReduced = window.matchMedia(
      '(prefers-reduced-motion: reduce)'
    ).matches;
    if (prefersReduced) return;

    const ctx = gsap.context(() => {
      gsap.from('.hero-stagger', {
        y: 28,
        opacity: 0,
        duration: 0.85,
        stagger: 0.11,
        ease: 'power3.out',
      });

      gsap.from('.hero-card-animate', {
        y: 36,
        opacity: 0,
        scale: 0.96,
        duration: 0.95,
        delay: 0.2,
        ease: 'power3.out',
      });

      gsap.utils.toArray<HTMLElement>('.reveal-section').forEach((section) => {
        const items = section.querySelectorAll('.reveal-item');
        if (items.length === 0) return;
        gsap.from(items, {
          y: 26,
          opacity: 0,
          duration: 0.7,
          stagger: 0.09,
          ease: 'power2.out',
          scrollTrigger: {
            trigger: section,
            start: 'top 82%',
            once: true,
          },
        });
      });
    }, rootRef);

    return () => ctx.revert();
  }, []);

  return (
    <div ref={rootRef} className="min-h-screen flex flex-col bg-[#F5F9FF]">
      <Navbar />

      <main className="flex-1">
        {/* 2. CINEMATIC HERO SECTION */}
        <section className="relative overflow-hidden veyra-hero-bg text-white">
          <div className="absolute inset-0 veyra-grid-dark opacity-70 pointer-events-none" />
          <div className="absolute -top-24 -right-24 w-96 h-96 rounded-full bg-[#2879E8]/25 blur-3xl veyra-orb-drift pointer-events-none" />
          <div className="absolute -bottom-24 -left-24 w-80 h-80 rounded-full bg-[#55C8FF]/15 blur-3xl veyra-orb-drift-slow pointer-events-none" />

          <div className="relative max-w-7xl mx-auto px-5 sm:px-8 py-16 sm:py-24 lg:py-28 grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
            <div className="lg:col-span-7 space-y-6">
              <div className="hero-stagger inline-flex items-center gap-2.5 px-3.5 py-1.5 rounded-full bg-white/8 border border-[#55C8FF]/30 text-xs font-semibold text-[#A7DBFF] backdrop-blur-md">
                <span className="w-2 h-2 rounded-full bg-[#55C8FF] shadow-[0_0_10px_#55C8FF]" />
                AI-Assisted Connected Healthcare Platform
              </div>

              <h1 className="hero-stagger font-display text-4xl sm:text-5xl lg:text-6xl font-bold tracking-tight leading-[1.08] text-white">
                Your health,{' '}
                <span className="bg-gradient-to-r from-[#63C9F5] via-[#9BE2FF] to-white bg-clip-text text-transparent">
                  all in one place.
                </span>
              </h1>

              <p className="hero-stagger text-base sm:text-lg text-[#BDD1EA] max-w-xl leading-relaxed">
                VEYRA connects scattered medical documents, human-verified health information,
                evidence-backed medicine safety, and consent-controlled patient-doctor collaboration.
              </p>

              <div className="hero-stagger flex flex-wrap items-center gap-3.5 pt-2">
                <a
                  href="#how-it-works"
                  className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-gradient-to-r from-[#1760CE] to-[#2879E8] hover:from-[#1D6CE0] hover:to-[#3A8BFF] text-white text-sm font-semibold shadow-[0_14px_32px_rgba(40,121,232,0.35)] transition-all hover:-translate-y-0.5"
                >
                  Explore VEYRA
                  <ArrowRight size={16} />
                </a>
                <button
                  type="button"
                  onClick={() => navigate('/login?role=PATIENT')}
                  className="inline-flex items-center gap-2 px-5 py-3.5 rounded-xl bg-white text-[#07152E] hover:bg-[#EAF2FC] text-sm font-semibold transition-all hover:-translate-y-0.5 cursor-pointer"
                >
                  Enter as Patient
                </button>
                <button
                  type="button"
                  onClick={() => navigate('/login?role=DOCTOR')}
                  className="inline-flex items-center gap-2 px-5 py-3.5 rounded-xl bg-white/8 hover:bg-white/15 border border-white/25 hover:border-[#63C9F5] text-white text-sm font-semibold transition-all hover:-translate-y-0.5 cursor-pointer"
                >
                  Enter as Doctor
                </button>
              </div>

              <div className="hero-stagger pt-3 flex flex-wrap items-center gap-x-6 gap-y-2 text-xs text-[#9BB6D9]">
                <span className="inline-flex items-center gap-1.5">
                  <ShieldCheck size={15} className="text-[#55C8FF]" />
                  Your records. Your control. Your consent.
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Clock size={15} className="text-[#55C8FF]" />
                  Time-bound doctor access
                </span>
              </div>
            </div>

            {/* Hero Interactive Visual Card */}
            <div className="lg:col-span-5 hero-card-animate">
              <div className="relative mx-auto max-w-md rounded-3xl bg-white/95 text-[#0F2544] p-6 sm:p-7 border border-[#D4E6FA] shadow-[0_32px_80px_rgba(4,12,28,0.45)] animate-veyra-float veyra-scan-line">
                <div className="flex items-center justify-between text-[10px] font-bold uppercase tracking-[1.4px] text-[#6B84A3]">
                  <span>VEYRA HEALTH OVERVIEW</span>
                  <span className="inline-flex items-center gap-1.5 text-emerald-600">
                    <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
                    CONSENT ACTIVE
                  </span>
                </div>

                <div className="mt-5 flex items-center gap-4">
                  <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-[#E6F1FF] to-[#CCE3FF] text-[#1559C5] flex items-center justify-center shrink-0">
                    <HeartPulse size={28} />
                  </div>
                  <div>
                    <h2 className="text-lg font-bold text-[#07152E]">
                      Unified Care Context
                    </h2>
                    <p className="text-xs text-[#5C718C] mt-0.5">
                      Prescriptions, labs &amp; safety checks in sync
                    </p>
                  </div>
                </div>

                <div className="mt-6 divide-y divide-[#EDF3FA]">
                  <Link
                    to="/login?role=PATIENT"
                    className="py-3.5 flex items-center gap-3.5 group"
                  >
                    <div className="w-10 h-10 rounded-xl bg-[#EDF5FF] text-[#2879E8] flex items-center justify-center shrink-0">
                      <FileText size={18} />
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-bold text-[#07152E]">
                        Verified Medical Records
                      </p>
                      <p className="text-xs text-[#6B84A3]">
                        Human-reviewed OCR &amp; structured timeline
                      </p>
                    </div>
                    <ArrowRight
                      size={16}
                      className="text-[#8FA4BD] group-hover:text-[#2879E8] group-hover:translate-x-1 transition-all"
                    />
                  </Link>

                  <Link
                    to="/login?role=PATIENT"
                    className="py-3.5 flex items-center gap-3.5 group"
                  >
                    <div className="w-10 h-10 rounded-xl bg-[#EDF5FF] text-[#2879E8] flex items-center justify-center shrink-0">
                      <ShieldCheck size={18} />
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-bold text-[#07152E]">
                        Medicine Safety Checks
                      </p>
                      <p className="text-xs text-[#6B84A3]">
                        Evidence-backed duplicate &amp; allergy alerts
                      </p>
                    </div>
                    <ArrowRight
                      size={16}
                      className="text-[#8FA4BD] group-hover:text-[#2879E8] group-hover:translate-x-1 transition-all"
                    />
                  </Link>

                  <Link
                    to="/login?role=DOCTOR"
                    className="py-3.5 flex items-center gap-3.5 group"
                  >
                    <div className="w-10 h-10 rounded-xl bg-[#EDF5FF] text-[#2879E8] flex items-center justify-center shrink-0">
                      <Stethoscope size={18} />
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-bold text-[#07152E]">
                        Doctor Collaboration
                      </p>
                      <p className="text-xs text-[#6B84A3]">
                        Only consented categories, never automatic
                      </p>
                    </div>
                    <ArrowRight
                      size={16}
                      className="text-[#8FA4BD] group-hover:text-[#2879E8] group-hover:translate-x-1 transition-all"
                    />
                  </Link>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* 3. VEYRA INTRODUCTION */}
        <section id="about" className="reveal-section py-20 bg-white border-b border-[#E1EAF5]">
          <div className="max-w-7xl mx-auto px-5 sm:px-8 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
            <div className="lg:col-span-5 reveal-item">
              <p className="text-xs font-bold uppercase tracking-[2px] text-[#2879E8]">
                WHY VEYRA EXISTS
              </p>
              <h2 className="mt-3 text-3xl sm:text-4xl font-bold tracking-tight text-[#07152E]">
                Healthcare records shouldn’t live in scattered folders.
              </h2>
            </div>
            <div className="lg:col-span-7 reveal-item space-y-4 text-[#4C6482] text-base leading-relaxed">
              <p>
                Patients carry paper prescriptions, PDF lab reports, and fragmented clinic notes
                between appointments—often missing critical context when it matters most.
              </p>
              <p>
                VEYRA turns raw medical documents into a verified, longitudinal health record while
                keeping the patient as the sole authority over who sees what and for how long.
              </p>
            </div>
          </div>
        </section>

        {/* 4. HOW VEYRA WORKS */}
        <section
          id="how-it-works"
          className="reveal-section py-20 sm:py-24 bg-[#F3F8FF] veyra-grid-light"
        >
          <div className="max-w-7xl mx-auto px-5 sm:px-8">
            <div className="text-center max-w-2xl mx-auto mb-14 reveal-item">
              <p className="text-xs font-bold uppercase tracking-[2px] text-[#2879E8]">
                HOW VEYRA WORKS
              </p>
              <h2 className="mt-3 text-3xl sm:text-4xl font-bold tracking-tight text-[#07152E]">
                From paper &amp; PDFs to verified clinical clarity.
              </h2>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
              {HOW_IT_WORKS_STEPS.map((item) => {
                const Icon = item.icon;
                return (
                  <div
                    key={item.step}
                    className="reveal-item rounded-2xl bg-white p-6 border border-[#DCE7F5] shadow-[0_12px_30px_rgba(10,34,72,0.05)] hover:-translate-y-1.5 transition-all"
                  >
                    <div className="flex items-center justify-between mb-5">
                      <div className="w-11 h-11 rounded-xl bg-[#EAF2FF] text-[#1559C5] flex items-center justify-center">
                        <Icon size={21} />
                      </div>
                      <span className="font-display text-xs font-extrabold tracking-widest text-[#8AA3C4]">
                        STEP {item.step}
                      </span>
                    </div>
                    <h3 className="text-lg font-bold text-[#07152E]">{item.title}</h3>
                    <p className="mt-2 text-sm text-[#5C718C] leading-relaxed">
                      {item.desc}
                    </p>
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        {/* 5. KEY CAPABILITIES */}
        <section id="capabilities" className="reveal-section py-20 sm:py-24 bg-white">
          <div className="max-w-7xl mx-auto px-5 sm:px-8">
            <div className="max-w-2xl mb-14 reveal-item">
              <p className="text-xs font-bold uppercase tracking-[2px] text-[#2879E8]">
                CORE CAPABILITIES
              </p>
              <h2 className="mt-3 text-3xl sm:text-4xl font-bold tracking-tight text-[#07152E]">
                Engineered for accuracy, clarity, and trust.
              </h2>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {CAPABILITIES.map((cap) => {
                const Icon = cap.icon;
                return (
                  <div
                    key={cap.title}
                    className="reveal-item rounded-2xl p-6 bg-[#F8FBFF] border border-[#DCE7F5] hover:border-[#2879E8]/50 hover:bg-white hover:shadow-[0_18px_40px_rgba(21,89,197,0.08)] transition-all"
                  >
                    <div className="w-11 h-11 rounded-xl bg-gradient-to-br from-[#1559C5] to-[#2879E8] text-white flex items-center justify-center mb-4">
                      <Icon size={20} />
                    </div>
                    <h3 className="text-lg font-bold text-[#07152E]">{cap.title}</h3>
                    <p className="mt-2 text-sm text-[#5C718C] leading-relaxed">
                      {cap.desc}
                    </p>
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        {/* 6. PATIENT AND DOCTOR PORTALS */}
        <section id="portals" className="reveal-section py-20 sm:py-24 bg-[#EFF5FF]">
          <div className="max-w-7xl mx-auto px-5 sm:px-8">
            <div className="text-center max-w-2xl mx-auto mb-14 reveal-item">
              <p className="text-xs font-bold uppercase tracking-[2px] text-[#2879E8]">
                ONE PLATFORM. TWO EXPERIENCES.
              </p>
              <h2 className="mt-3 text-3xl sm:text-4xl font-bold tracking-tight text-[#07152E]">
                Healthcare works better together.
              </h2>
              <p className="mt-3 text-sm sm:text-base text-[#5C718C]">
                Purpose-built spaces for the people who receive care and the clinicians who deliver it.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-7 max-w-5xl mx-auto">
              {/* Patient Card */}
              <div className="reveal-item rounded-3xl bg-white p-8 border border-[#D4E3F5] shadow-[0_16px_42px_rgba(10,34,72,0.06)] flex flex-col justify-between">
                <div>
                  <div className="w-13 h-13 rounded-2xl bg-[#EAF2FF] text-[#1559C5] flex items-center justify-center mb-6">
                    <HeartPulse size={26} />
                  </div>
                  <p className="text-xs font-bold uppercase tracking-[1.6px] text-[#2879E8]">
                    PATIENT PORTAL
                  </p>
                  <h3 className="mt-2 text-2xl font-bold text-[#07152E]">
                    Your health, in your hands.
                  </h3>
                  <p className="mt-3 text-sm text-[#5C718C] leading-relaxed">
                    Upload documents, verify OCR extractions, track your medical timeline, review
                    safety alerts, and grant or revoke doctor access anytime.
                  </p>
                  <ul className="mt-5 space-y-2 text-xs text-[#344E70]">
                    <li className="flex items-center gap-2">
                      <CheckCircle2 size={15} className="text-[#2879E8]" />
                      Human-in-the-loop OCR verification
                    </li>
                    <li className="flex items-center gap-2">
                      <CheckCircle2 size={15} className="text-[#2879E8]" />
                      Bilingual English / Hindi AI Health Summary
                    </li>
                    <li className="flex items-center gap-2">
                      <CheckCircle2 size={15} className="text-[#2879E8]" />
                      Emergency HealthPass with explicit consent
                    </li>
                  </ul>
                </div>

                <div className="mt-7 pt-5 border-t border-[#EDF3FA]">
                  <button
                    type="button"
                    onClick={() => navigate('/login?role=PATIENT')}
                    className="inline-flex items-center gap-2 text-sm font-bold text-[#1559C5] hover:gap-3 transition-all cursor-pointer"
                  >
                    Enter as Patient <ArrowRight size={16} />
                  </button>
                </div>
              </div>

              {/* Doctor Card */}
              <div className="reveal-item rounded-3xl bg-gradient-to-br from-[#07152E] via-[#0B2042] to-[#133873] text-white p-8 border border-[#1E3D70] shadow-[0_22px_54px_rgba(7,21,46,0.24)] flex flex-col justify-between">
                <div>
                  <div className="w-13 h-13 rounded-2xl bg-white/10 text-[#63C9F5] flex items-center justify-center mb-6">
                    <Stethoscope size={26} />
                  </div>
                  <p className="text-xs font-bold uppercase tracking-[1.6px] text-[#63C9F5]">
                    DOCTOR PORTAL
                  </p>
                  <h3 className="mt-2 text-2xl font-bold text-white">
                    Better context. Better care.
                  </h3>
                  <p className="mt-3 text-sm text-[#B8CBE4] leading-relaxed">
                    View only patients who have explicitly granted access, inspect authorised records
                    and safety flags, draft prescriptions, and log consultations.
                  </p>
                  <ul className="mt-5 space-y-2 text-xs text-[#D4E4F7]">
                    <li className="flex items-center gap-2">
                      <CheckCircle2 size={15} className="text-[#63C9F5]" />
                      Consent-scoped patient directory &amp; expiry visibility
                    </li>
                    <li className="flex items-center gap-2">
                      <CheckCircle2 size={15} className="text-[#63C9F5]" />
                      Verified prescriptions, labs &amp; safety alerts in one view
                    </li>
                    <li className="flex items-center gap-2">
                      <CheckCircle2 size={15} className="text-[#63C9F5]" />
                      Structured consultation notes attributed to source records
                    </li>
                  </ul>
                </div>

                <div className="mt-7 pt-5 border-t border-white/12">
                  <button
                    type="button"
                    onClick={() => navigate('/login?role=DOCTOR')}
                    className="inline-flex items-center gap-2 text-sm font-bold text-[#63C9F5] hover:gap-3 transition-all cursor-pointer"
                  >
                    Enter as Doctor <ArrowRight size={16} />
                  </button>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* 7. SECURITY & CONSENT */}
        <section id="security" className="reveal-section py-20 sm:py-24 bg-white">
          <div className="max-w-7xl mx-auto px-5 sm:px-8 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
            <div className="lg:col-span-6 reveal-item space-y-4">
              <p className="text-xs font-bold uppercase tracking-[2px] text-[#2879E8]">
                SECURITY &amp; CONSENT ARCHITECTURE
              </p>
              <h2 className="text-3xl sm:text-4xl font-bold tracking-tight text-[#07152E]">
                Zero silent access. Every share is explicit and auditable.
              </h2>
              <p className="text-sm sm:text-base text-[#5C718C] leading-relaxed">
                Logging in as a doctor never automatically unlocks patient records. Access is
                granted per category, bounded by an expiry date, and enforced on the backend.
              </p>
            </div>

            <div className="lg:col-span-6 reveal-item">
              <div className="rounded-2xl bg-[#F6FAFF] border border-[#D4E3F5] p-6 space-y-3.5">
                {[
                  {
                    title: 'Category-Level Granularity',
                    desc: 'Share only Prescriptions, Lab Reports, or Timeline—never all-or-nothing.',
                  },
                  {
                    title: 'Time-Bound Expiry & Instant Revoke',
                    desc: 'Every grant carries an expiry timestamp and can be revoked immediately.',
                  },
                  {
                    title: 'Human-Verified Clinical Data',
                    desc: 'OCR extractions remain pending until reviewed and confirmed.',
                  },
                ].map((row) => (
                  <div
                    key={row.title}
                    className="flex items-start gap-3.5 p-4 rounded-xl bg-white border border-[#E1ECF8]"
                  >
                    <ShieldCheck size={19} className="text-[#2879E8] shrink-0 mt-0.5" />
                    <div>
                      <h3 className="text-sm font-bold text-[#07152E]">{row.title}</h3>
                      <p className="text-xs text-[#5C718C] mt-0.5">{row.desc}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* 8. FINAL CTA */}
        <section className="reveal-section py-20 bg-gradient-to-r from-[#07152E] via-[#0E2854] to-[#15458E] text-white relative overflow-hidden">
          <div className="absolute inset-0 veyra-grid-dark opacity-45 pointer-events-none" />
          <div className="relative max-w-4xl mx-auto px-5 sm:px-8 text-center space-y-6 reveal-item">
            <h2 className="font-display text-3xl sm:text-4xl font-bold tracking-tight">
              Ready to experience connected, consent-first healthcare?
            </h2>
            <p className="text-sm sm:text-base text-[#BFD4EE] max-w-xl mx-auto">
              Sign in as a Patient or Doctor to explore VEYRA’s full interactive workflow.
            </p>
            <div className="flex flex-wrap justify-center gap-3.5 pt-2">
              <Link
                to="/register"
                className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-white text-[#07152E] hover:bg-[#EAF2FC] text-sm font-bold transition-all"
              >
                Create VEYRA Account
                <ArrowRight size={16} />
              </Link>
              <Link
                to="/login"
                className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-white/10 hover:bg-white/20 border border-white/25 text-white text-sm font-semibold transition-all"
              >
                Sign In to Portal
              </Link>
            </div>
          </div>
        </section>
      </main>

      <Footer />
    </div>
  );
}
