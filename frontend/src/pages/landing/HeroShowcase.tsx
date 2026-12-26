import { useNavigate } from 'react-router-dom';
import { Activity, ArrowRight, FileText, HeartPulse, Pill, ShieldCheck, Sparkles, Clock, UserCheck } from 'lucide-react';
import { HeroDecor, RotatingWord } from './LandingExtras';
import './HeroShowcase.css';

const CARDS = [
  { label: 'Medical Records', icon: FileText, x: 2, y: 14 },
  { label: 'Prescriptions', icon: Pill, x: 0, y: 40 },
  { label: 'Timeline', icon: Activity, x: 6, y: 66 },
  { label: 'AI Summary', icon: Sparkles, x: 68, y: 9 },
  { label: 'Medicine Safety', icon: ShieldCheck, x: 72, y: 36 },
  { label: 'HealthPass', icon: HeartPulse, x: 68, y: 63 },
];

export function HeroShowcase() {
  const navigate = useNavigate();
  const patient = () => navigate('/login?role=PATIENT');

  return (
    <section className="vh">
      <HeroDecor />
      <div className="vh-main">
        <div>
          <p className="vh-eyebrow">Your health, connected</p>
          <h1>Your health,<br /><em><RotatingWord /></em></h1>
          <p className="vh-text">
            VEYRA connects scattered medical documents, human-verified health information,
            evidence-backed medicine safety, and consent-controlled patient-doctor collaboration.
          </p>
          <div className="vh-actions">
            <a className="vh-primary" href="#how-it-works">Explore VEYRA <ArrowRight size={16} /></a>
            <button type="button" onClick={patient}>Enter as Patient</button>
            <button type="button" onClick={() => navigate('/login?role=DOCTOR')}>Enter as Doctor</button>
          </div>
        </div>

        <div className="vh-stage">
          <svg viewBox="0 0 400 520" aria-hidden="true">
            <defs>
              <linearGradient id="vhBody" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0" stopColor="#e0f2fe" stopOpacity=".95" />
                <stop offset=".5" stopColor="#38bdf8" stopOpacity=".55" />
                <stop offset="1" stopColor="#1d4ed8" stopOpacity=".85" />
              </linearGradient>
              <radialGradient id="vhGlow">
                <stop offset="0" stopColor="#fff" />
                <stop offset=".3" stopColor="#7dd3fc" />
                <stop offset="1" stopColor="#38bdf8" stopOpacity="0" />
              </radialGradient>
            </defs>
            {[[150, 30], [118, 46], [86, 62]].map(([rx, ry]) => (
              <ellipse key={rx} className="vh-plate" cx="200" cy="462" rx={rx} ry={ry / 2} />
            ))}
            <g fill="url(#vhBody)" stroke="#bae6fd" strokeWidth="1.5">
              <ellipse cx="200" cy="62" rx="27" ry="33" />
              <path d="M189 94h22l3 18c22 5 40 10 46 26 8 22 9 52 17 80l12 52c3 12-9 16-13 5l-19-55-20-58-6 46c-2 20 14 40 13 68l-9 86-5 88c2 12-20 14-21 1l-2-88-7-70-7 70-2 88c-1 13-23 11-21-1l-5-88-9-86c-1-28 15-48 13-68l-6-46-20 58-19 55c-4 11-16 7-13-5l12-52c8-28 9-58 17-80 6-16 24-21 46-26z" />
            </g>
            <circle className="vh-heart" cx="208" cy="160" r="42" fill="url(#vhGlow)" />
            <g className="vh-rings">
              <ellipse cx="200" cy="190" rx="170" ry="48" transform="rotate(-16 200 190)" />
              <ellipse cx="200" cy="262" rx="182" ry="56" transform="rotate(14 200 262)" />
              <ellipse cx="200" cy="340" rx="140" ry="36" transform="rotate(-8 200 340)" />
            </g>
          </svg>
          {CARDS.map(({ label, icon: Icon, x, y }, i) => (
            <button key={label} type="button" className="vh-chip" style={{ left: `${x}%`, top: `${y}%`, animationDelay: `${-i}s` }} onClick={patient}>
              <Icon size={18} /> {label} <ArrowRight size={14} />
            </button>
          ))}
        </div>
      </div>

      <div className="vh-bar">
        <div><h2>Care that <em>connects.</em></h2></div>
        <p>From your first upload to sharing with your doctor, VEYRA keeps everything together.</p>
        <span><UserCheck size={22} />Human verified</span>
        <span><ShieldCheck size={22} />Your consent</span>
        <span><Clock size={22} />Time-bound access</span>
      </div>
    </section>
  );
}
