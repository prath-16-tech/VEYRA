import { useEffect, useState } from 'react';
import { Object3D } from '../../components/experience/Object3D';
import './LandingExtras.css';

const STEPS = [
  { title: 'Upload', text: 'Add a prescription or lab report as a PDF or photo.', shape: 'documents', colors: '#06205c,#0369a1,#0ea5e9' },
  { title: 'Review', text: 'Check every extracted medicine before it is saved.', shape: 'safety', colors: '#2e1065,#6d28d9,#a855f7' },
  { title: 'Track', text: 'See your history as one connected timeline.', shape: 'timeline', colors: '#022c22,#047857,#14b8a6' },
  { title: 'Share', text: 'You decide which doctor can see your records, and for how long.', shape: 'settings', colors: '#4c0519,#be123c,#f43f5e' },
];

/** Scroll progress bar at the top of the page. */
export function ScrollProgress() {
  const [done, setDone] = useState(0);
  useEffect(() => {
    const update = () => setDone(window.scrollY / Math.max(1, document.documentElement.scrollHeight - window.innerHeight));
    update();
    window.addEventListener('scroll', update, { passive: true });
    return () => window.removeEventListener('scroll', update);
  }, []);
  return <div className="vx-progress" style={{ transform: `scaleX(${done})` }} />;
}

/** Drifting light blobs and a heartbeat line behind the hero text. */
export function HeroDecor() {
  return (
    <div className="vx-hero" aria-hidden="true">
      <span /><span /><span />
      <svg viewBox="0 0 1200 80" preserveAspectRatio="none">
        <path d="M0 40H240l18-24 22 52 20-40 14 12H600l18-30 24 58 18-28H900l16-18 20 34 14-16H1200" />
      </svg>
    </div>
  );
}

/** Clickable 3D walkthrough; plays by itself until the visitor picks a step. */
export function Journey() {
  const [active, setActive] = useState(0);
  const [auto, setAuto] = useState(true);
  useEffect(() => {
    if (!auto || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const timer = setInterval(() => setActive((i) => (i + 1) % STEPS.length), 3500);
    return () => clearInterval(timer);
  }, [auto]);
  const step = STEPS[active];

  return (
    <section className="vx-journey">
      <div className="vx-card" style={{ backgroundImage: `linear-gradient(120deg,${step.colors})` }}>
        <div>
          <p className="vx-eyebrow">Your record’s journey</p>
          <h2>{step.title}</h2>
          <p>{step.text}</p>
          <div className="vx-tabs">
            {STEPS.map((s, i) => (
              <button key={s.title} type="button" aria-pressed={i === active} onClick={() => { setActive(i); setAuto(false); }}>
                {i + 1}. {s.title}
              </button>
            ))}
          </div>
        </div>
        <div className="vx-stage"><Object3D key={step.shape} kind={step.shape} /></div>
      </div>
    </section>
  );
}

const WORDS = ['all in one place.', 'verified by you.', 'shared on your terms.', 'clear at a glance.'];

export function RotatingWord() {
  const [i, setI] = useState(0);
  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const timer = setInterval(() => setI((n) => (n + 1) % WORDS.length), 2600);
    return () => clearInterval(timer);
  }, []);
  return <span key={i} className="vx-word">{WORDS[i]}</span>;
}

export function PortalSwitch() {
  const [who, setWho] = useState<'patient' | 'doctor'>('patient');
  return (
    <div className="vx-switch" data-who={who}>
      {(['patient', 'doctor'] as const).map((w) => (
        <button key={w} type="button" aria-pressed={who === w} onClick={() => setWho(w)}>{w === 'patient' ? 'I am a Patient' : 'I am a Doctor'}</button>
      ))}
    </div>
  );
}

const GUIDE: [string, string][] = [
  ['.veyra-hero-bg', 'Start here: enter the patient or doctor portal.'],
  ['.vx-journey', 'Click a step to see how a record moves through VEYRA.'],
  ['#about', 'What VEYRA is and the problem it addresses.'],
  ['#how-it-works', 'The steps from a paper document to a verified record.'],
  ['#capabilities', 'The main features of the platform.'],
  ['#portals', 'Choose Patient or Doctor to compare the two spaces.'],
  ['#security', 'How consent and access control work.'],
];

/** Small note beside the cursor that explains the section under it. */
export function SectionGuide() {
  const [tip, setTip] = useState<{ text: string; x: number; y: number } | null>(null);
  useEffect(() => {
    if (window.matchMedia('(pointer: coarse)').matches) return;
    const move = (e: PointerEvent) => {
      const el = e.target as Element;
      const match = el.closest('button, a') ? undefined : GUIDE.find(([selector]) => el.closest(selector));
      setTip(match ? { text: match[1], x: Math.min(e.clientX + 18, window.innerWidth - 260), y: Math.min(e.clientY + 18, window.innerHeight - 70) } : null);
      document.documentElement.style.setProperty('--vx-x', `${e.clientX}px`);
      document.documentElement.style.setProperty('--vx-y', `${e.clientY}px`);
    };
    window.addEventListener('pointermove', move);
    return () => window.removeEventListener('pointermove', move);
  }, []);
  return tip && <div className="vx-tip" style={{ left: tip.x, top: tip.y }}>{tip.text}</div>;
}
