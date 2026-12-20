import './InsightExperiencePanel.css';
import { useState } from 'react';
import { Activity, ArrowUpRight, CheckCircle2, Clock3 as ClockIcon, FileSearch, Fingerprint, LockKeyhole as LockKeyIcon, Network, Pill, ShieldCheck, Sparkles, type LucideIcon } from 'lucide-react';

type PanelKind = 'documents' | 'timeline' | 'safety' | 'summary' | 'healthpass' | 'prescriptions' | 'settings';

const CONFIG: Record<PanelKind, { eyebrow: string; title: string; description: string; center: LucideIcon; nodes: { label: string; detail: string; icon: LucideIcon }[]; footer: string }> = {
  documents: { eyebrow: 'DOCUMENT INTELLIGENCE', title: 'Every record, understood.', description: 'A transparent review path from uploaded file to verified medical information.', center: FileSearch, nodes: [{ label: 'Upload', detail: 'Your file enters a secure review queue.', icon: FileSearch }, { label: 'Extract', detail: 'OCR structures readable fields for review.', icon: Sparkles }, { label: 'Verify', detail: 'You confirm or correct uncertain fields.', icon: CheckCircle2 }], footer: 'Human verification stays in control' },
  timeline: { eyebrow: 'CONNECTED HEALTH HISTORY', title: 'Your health, in context.', description: 'Clinical events connect into one chronological picture—not isolated files.', center: Activity, nodes: [{ label: 'Records', detail: 'Verified documents anchor the history.', icon: FileSearch }, { label: 'Visits', detail: 'Consultations add clinical context.', icon: Activity }, { label: 'Medicines', detail: 'Prescriptions connect treatment over time.', icon: Pill }], footer: 'Chronology built from your records' },
  safety: { eyebrow: 'MEDICINE SAFETY INTELLIGENCE', title: 'Signals worth a closer look.', description: 'Review evidence-backed alerts across documented medicines and allergies.', center: ShieldCheck, nodes: [{ label: 'Ingredients', detail: 'Check for duplicate active ingredients.', icon: Pill }, { label: 'Interactions', detail: 'Surface documented interaction findings.', icon: Network }, { label: 'Allergies', detail: 'Cross-check against documented allergies.', icon: ShieldCheck }], footer: 'Always review findings with your clinician' },
  summary: { eyebrow: 'AI HEALTH INTELLIGENCE', title: 'Complex records. Clearer context.', description: 'A structured overview connects key findings back to their source documents.', center: Sparkles, nodes: [{ label: 'History', detail: 'Build context from verified records.', icon: Activity }, { label: 'Findings', detail: 'Bring important details into focus.', icon: Sparkles }, { label: 'Sources', detail: 'Trace statements to source documents.', icon: FileSearch }], footer: 'Summary is not a medical diagnosis' },
  prescriptions: { eyebrow: 'MEDICATION ROUTINE', title: 'A clearer rhythm for every prescription.', description: 'See active, completed and upcoming medication entries as a daily treatment rhythm.', center: Pill, nodes: [{ label: 'Morning', detail: 'Review medicines scheduled for the morning.', icon: Activity }, { label: 'Afternoon', detail: 'Keep daytime doses visible in one routine.', icon: ClockIcon }, { label: 'Evening', detail: 'Track later doses and completed entries.', icon: CheckCircle2 }], footer: 'Follow the prescription provided by your clinician' },
  settings: { eyebrow: 'CONSENT & PROFILE CONTROL', title: 'Your data. Your decisions.', description: 'A permission-first control space for reviewing access, consent categories and account details.', center: Fingerprint, nodes: [{ label: 'Access', detail: 'Review which clinicians currently have access.', icon: LockKeyIcon }, { label: 'Categories', detail: 'Inspect the information categories you share.', icon: ShieldCheck }, { label: 'Audit', detail: 'Review recent consent activity and changes.', icon: Activity }], footer: 'You remain in control of sharing' },
  healthpass: { eyebrow: 'PRIVACY-FIRST EMERGENCY ACCESS', title: 'Your essentials. Your permission.', description: 'A protected emergency identity that stays hidden until you explicitly enable display.', center: Fingerprint, nodes: [{ label: 'Identity', detail: 'Show essential patient details.', icon: Fingerprint }, { label: 'Safety', detail: 'Surface documented allergies and conditions.', icon: ShieldCheck }, { label: 'Consent', detail: 'You control when the pass is visible.', icon: CheckCircle2 }], footer: 'Private by default · Consent controlled' },
};

export function InsightExperiencePanel({ kind }: { kind: PanelKind }) {
  const config = CONFIG[kind];
  const [active, setActive] = useState(0);
  const Center = config.center;
  const selected = config.nodes[active];
  const SelectedIcon = selected.icon;

  return (
    <section className={`insight-experience insight-${kind} relative isolate overflow-hidden rounded-[28px] border border-[#1C4774] bg-[#061A35] p-5 text-white shadow-[0_22px_65px_rgba(9,37,75,.16)] sm:p-7`}>
      <div className="pointer-events-none absolute -right-20 -top-28 h-72 w-72 rounded-full bg-[#1676D2]/20 blur-3xl" />
      <div className="pointer-events-none absolute -bottom-28 left-1/3 h-64 w-64 rounded-full bg-[#31C5E8]/10 blur-3xl" />
      <div className="relative grid gap-7 lg:grid-cols-[1.05fr_.95fr] lg:items-center">
        <div className="space-y-4">
          <div className="inline-flex items-center gap-2 rounded-full border border-cyan-300/20 bg-cyan-300/10 px-3 py-1.5 text-[10px] font-bold tracking-[.2em] text-cyan-200"><span className="h-1.5 w-1.5 animate-pulse rounded-full bg-cyan-300" />{config.eyebrow}</div>
          <div><h2 className="max-w-lg text-2xl font-bold tracking-tight sm:text-3xl">{config.title}</h2><p className="mt-2 max-w-lg text-sm leading-6 text-blue-100/70">{config.description}</p></div>
          <div className="flex items-center gap-2 text-xs font-semibold text-cyan-200"><ShieldCheck size={15} /> {config.footer}</div>
        </div>
        <div className={`insight-visual insight-visual-${kind} relative mx-auto flex min-h-[250px] w-full max-w-[440px] items-center justify-center`}>
          <div className="visual-grid" />
          {kind === 'documents' && <><div className="doc-sheet"><span/><span/><span/><span/></div><div className="scan-beam"/></>}
          {kind === 'timeline' && <div className="timeline-track"><i/><i/><i/><i/><i/></div>}
          {kind === 'safety' && <><div className="safety-radar"/><div className="safety-links"><i/><i/><i/><i/></div></>}
          {kind === 'summary' && <div className="summary-bars"><i/><i/><i/><i/><i/><i/></div>}
          {kind === 'healthpass' && <><div className="pass-ring"/><div className="pass-card"><Fingerprint size={38}/><b>HEALTH PASS</b><small>EMERGENCY PROFILE</small><span>•••• •••• ••••</span></div></>}
          {kind === 'prescriptions' && <div className="dose-clock"><div className="dose-hand"/><span>08:00</span><span>13:00</span><span>20:00</span></div>}
          {kind === 'settings' && <div className="permission-stack"><i/><i/><i/><i/></div>}
          {kind !== 'healthpass' && <div className="visual-core"><Center size={30}/><span>VEYRA</span></div>}
          <div className="visual-node visual-node-a">{config.nodes[0].label}</div><div className="visual-node visual-node-b">{config.nodes[1].label}</div><div className="visual-node visual-node-c">{config.nodes[2].label}</div>
        </div>
      </div>
      <div className="relative mt-3 flex items-center gap-3 rounded-2xl border border-white/10 bg-white/[.07] p-3.5 backdrop-blur-sm">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-cyan-300/10 text-cyan-200"><SelectedIcon size={18} /></div>
        <div className="min-w-0 flex-1"><p className="text-xs font-bold text-white">{selected.label}</p><p className="mt-0.5 text-xs leading-5 text-blue-100/65">{selected.detail}</p></div>
        <span className="hidden rounded-full bg-emerald-300/10 px-2.5 py-1 text-[9px] font-bold tracking-wider text-emerald-200 sm:inline-flex">EXPLORE</span>
      </div>
    </section>
  );
}
