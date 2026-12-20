import { useEffect, useState } from 'react';
import { BookOpen, ShieldAlert } from 'lucide-react';
import { safetyService } from '../../../services/safetyService';
import type { MedicineSafetyAlert } from '../../../types';
import { formatDate } from '../../../utils/formatters';
import { PageHeader } from '../../../components/common/PageHeader';
import { DoctorExperiencePanel } from '../../../components/experience/DoctorExperiencePanel';
import { LoadingSpinner } from '../../../components/common/LoadingSpinner';
import { ErrorState } from '../../../components/common/ErrorState';
import { Card } from '../../../components/ui/Card';
import { Badge } from '../../../components/ui/Badge';

export function DoctorSafetyPage() {
  const [alerts, setAlerts] = useState<MedicineSafetyAlert[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await safetyService.listSafetyAlerts();
      setAlerts(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to load safety alerts.'
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  if (loading) return <LoadingSpinner label="Loading clinical safety alerts..." fullPage />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="CLINICAL SAFETY REVIEW"
        title="Medicine Safety Alerts"
        subtitle="Evidence-backed alerts across consented patient records."
      />

      <DoctorExperiencePanel mode="safety" />

      <div className="space-y-4">
        {alerts.map((al) => (
          <Card key={al.id} variant="elevated" className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <ShieldAlert size={17} className="text-amber-600" />
                <h2 className="text-base font-bold text-[#07152E]">
                  {al.title}
                </h2>
              </div>
              <div className="flex items-center gap-2">
                <Badge
                  tone={
                    al.severity === 'HIGH'
                      ? 'red'
                      : al.severity === 'MODERATE'
                      ? 'amber'
                      : 'blue'
                  }
                >
                  {al.severity}
                </Badge>
                <Badge tone="slate">{al.reviewStatus}</Badge>
              </div>
            </div>

            <p className="text-sm text-[#4A6280]">{al.reason}</p>

            <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[#EDF3FA] text-xs text-[#6B84A3]">
              <span className="inline-flex items-center gap-1.5">
                <BookOpen size={14} className="text-[#2879E8]" />
                {al.evidenceSource}
              </span>
              <span>{formatDate(al.detectedAt)}</span>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
