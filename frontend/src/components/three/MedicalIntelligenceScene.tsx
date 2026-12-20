import { useRef, useState } from 'react';
import type { MouseEvent } from 'react';
import { Activity, FileText, HeartPulse, Pill, ShieldCheck } from 'lucide-react';
import './MedicalIntelligenceScene.css';

type Props = { compact?: boolean; label?: string };

/** Lightweight CSS 3D scene: interactive visual storytelling without WebGL/GPU requirements. */
export function MedicalIntelligenceScene({ compact = false, label = 'Connected medical intelligence' }: Props) {
  const sceneRef = useRef<HTMLDivElement>(null);
  const [active, setActive] = useState('Records');
  const move = (event: MouseEvent<HTMLDivElement>) => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const rect = event.currentTarget.getBoundingClientRect();
    const x = (event.clientX - rect.left) / rect.width - 0.5;
    const y = (event.clientY - rect.top) / rect.height - 0.5;
    sceneRef.current?.style.setProperty('--tilt-y', `${x * 13}deg`);
    sceneRef.current?.style.setProperty('--tilt-x', `${-y * 11}deg`);
  };
  const reset = () => {
    sceneRef.current?.style.setProperty('--tilt-y', '0deg');
    sceneRef.current?.style.setProperty('--tilt-x', '0deg');
  };
  const nodes = [
    { name: 'Records', icon: FileText, detail: 'Verified documents and history' },
    { name: 'Safety', icon: ShieldCheck, detail: 'Evidence-linked safety checks' },
    { name: 'Medicines', icon: Pill, detail: 'Structured prescription history' },
    { name: 'Health', icon: HeartPulse, detail: 'Connected patient context' },
  ];
  const selected = nodes.find((node) => node.name === active) ?? nodes[0];
  return (
    <section className={`veyra-intel ${compact ? 'veyra-intel--compact' : ''}`} aria-label={label}>
      <div className="veyra-intel__top"><span className="veyra-intel__pulse" /> LIVE HEALTH INTELLIGENCE <span className="veyra-intel__topline" /></div>
      <div ref={sceneRef} className="veyra-intel__stage" onMouseMove={move} onMouseLeave={reset}>
        <div className="veyra-intel__grid" />
        <div className="veyra-intel__orbit veyra-intel__orbit--one" />
        <div className="veyra-intel__orbit veyra-intel__orbit--two" />
        <div className="veyra-intel__core"><div className="veyra-intel__core-inner"><Activity size={compact ? 28 : 38} /><span>VEYRA</span></div></div>
        {nodes.map(({ name, icon: Icon }, index) => (
          <button key={name} type="button" className={`veyra-intel__node veyra-intel__node--${index + 1} ${active === name ? 'is-active' : ''}`} onClick={() => setActive(name)} aria-pressed={active === name}>
            <Icon size={17} /><span>{name}</span>
          </button>
        ))}
        <span className="veyra-intel__particle veyra-intel__particle--a" /><span className="veyra-intel__particle veyra-intel__particle--b" /><span className="veyra-intel__particle veyra-intel__particle--c" />
      </div>
      <div className="veyra-intel__detail"><span className="veyra-intel__detail-icon"><selected.icon size={17} /></span><span><strong>{selected.name}</strong><small>{selected.detail}</small></span><span className="veyra-intel__detail-status">CONNECTED</span></div>
    </section>
  );
}
