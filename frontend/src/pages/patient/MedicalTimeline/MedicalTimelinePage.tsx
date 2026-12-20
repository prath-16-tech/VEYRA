import { useEffect, useState } from 'react';
import {
  Activity,
  CheckCircle2,
  Clock,
  FileCheck2,
  FlaskConical,
  Pill,
  Stethoscope,
} from 'lucide-react';
import { patientService } from '../../../services/patientService';
import type { TimelineEvent, TimelineEventType } from '../../../types';
import { formatDate } from '../../../utils/formatters';
import { PageHeader } from '../../../components/common/PageHeader';
import { LoadingSpinner } from '../../../components/common/LoadingSpinner';
import { ErrorState } from '../../../components/common/ErrorState';
import { EmptyState } from '../../../components/common/EmptyState';
import { Card } from '../../../components/ui/Card';
import { Badge } from '../../../components/ui/Badge';
import { InsightExperiencePanel } from '../../../components/experience/InsightExperiencePanel';

const TYPE_META: Record<
  TimelineEventType,
  { label: string; icon: typeof Activity }
> = {
  PRESCRIPTION: { label: 'Prescription', icon: Pill },
  LAB_REPORT: { label: 'Lab Report', icon: FlaskConical },
  CONSULTATION: { label: 'Consultation', icon: Stethoscope },
  VERIFIED_RECORD: { label: 'Verified Record', icon: FileCheck2 },
};

export function MedicalTimelinePage() {
  const [events, setEvents] = useState<TimelineEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<'ALL' | TimelineEventType>('ALL');

  const loadTimeline = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await patientService.getTimeline();
      setEvents(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to load timeline.'
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadTimeline();
  }, []);

  const filtered = events.filter(
    (e) => filter === 'ALL' || e.type === filter
  );

  if (loading) return <LoadingSpinner label="Building medical timeline..." fullPage />;
  if (error) return <ErrorState message={error} onRetry={loadTimeline} />;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="LONGITUDINAL HISTORY"
        title="Medical Timeline"
        subtitle="A chronological record of your prescriptions, lab reports, consultations, and verified documents."
      />

      <InsightExperiencePanel kind="timeline" />

      <div className="flex flex-wrap gap-2">
        {(
          [
            ['ALL', 'All Events'],
            ['PRESCRIPTION', 'Prescriptions'],
            ['LAB_REPORT', 'Lab Reports'],
            ['CONSULTATION', 'Consultations'],
            ['VERIFIED_RECORD', 'Verified Records'],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setFilter(key)}
            className={`px-3.5 py-2 rounded-xl text-xs font-semibold border transition-colors cursor-pointer ${
              filter === key
                ? 'bg-[#07152E] text-white border-[#07152E]'
                : 'bg-white text-[#5C718C] border-[#DCE7F5] hover:border-[#2879E8]'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {filtered.length === 0 ? (
        <EmptyState
          title="No timeline events"
          description="No events match this category yet."
        />
      ) : (
        <div className="relative pl-6 sm:pl-8 space-y-5 before:content-[''] before:absolute before:left-2.5 sm:before:left-3.5 before:top-2 before:bottom-2 before:w-0.5 before:bg-[#CFE0F5]">
          {filtered.map((evt) => {
            const meta = TYPE_META[evt.type];
            const Icon = meta.icon;
            return (
              <div key={evt.id} className="relative">
                <div className="absolute -left-6 sm:-left-8 top-4 w-6 h-6 rounded-full bg-[#2879E8] text-white flex items-center justify-center ring-4 ring-[#F4F8FF]">
                  <Icon size={12} />
                </div>

                <Card className="space-y-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Badge tone="blue">{meta.label}</Badge>
                      <span className="text-xs font-semibold text-[#6B84A3]">
                        {formatDate(evt.date)}
                      </span>
                    </div>
                    <Badge tone={evt.verified ? 'green' : 'amber'}>
                      {evt.verified ? (
                        <>
                          <CheckCircle2 size={12} /> Verified
                        </>
                      ) : (
                        <>
                          <Clock size={12} /> Pending Review
                        </>
                      )}
                    </Badge>
                  </div>

                  <h2 className="text-base font-bold text-[#07152E]">
                    {evt.title}
                  </h2>
                  <p className="text-sm text-[#5C718C]">{evt.subtitle}</p>

                  {evt.provider && (
                    <p className="text-xs font-medium text-[#344E70]">
                      Provider: {evt.provider}
                    </p>
                  )}
                </Card>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
