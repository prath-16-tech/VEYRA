import { useEffect, useState } from 'react';
import { BookOpen, Info, ShieldAlert } from 'lucide-react';
import { safetyService } from '../../../services/safetyService';
import type { MedicineSafetyAlert, SafetyAlertSeverity } from '../../../types';
import { formatDate } from '../../../utils/formatters';
import { PageHeader } from '../../../components/common/PageHeader';
import { LoadingSpinner } from '../../../components/common/LoadingSpinner';
import { ErrorState } from '../../../components/common/ErrorState';
import { EmptyState } from '../../../components/common/EmptyState';
import { Card } from '../../../components/ui/Card';
import { Badge } from '../../../components/ui/Badge';
import { InsightExperiencePanel } from '../../../components/experience/InsightExperiencePanel';

export function MedicineSafetyPage() {
  const [alerts, setAlerts] = useState<MedicineSafetyAlert[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [severityFilter, setSeverityFilter] = useState<
    'ALL' | SafetyAlertSeverity
  >('ALL');

  const loadAlerts = async () => {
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
    void loadAlerts();
  }, []);

  const filtered = alerts.filter(
    (a) => severityFilter === 'ALL' || a.severity === severityFilter
  );

  if (loading) return <LoadingSpinner label="Loading medicine safety checks..." fullPage />;
  if (error) return <ErrorState message={error} onRetry={loadAlerts} />;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="EVIDENCE-BACKED SAFETY"
        title="Medicine Safety"
        subtitle="Alerts surfaced by the backend safety service for duplicate active ingredients, documented interactions, and allergy cross-checks."
      />

      <InsightExperiencePanel kind="safety" />

      <div className="p-4 rounded-2xl bg-[#EEF5FF] border border-[#CFE1F7] flex items-start gap-3 text-xs text-[#1D3E6E]">
        <Info size={16} className="text-[#2879E8] shrink-0 mt-0.5" />
        <span>
          VEYRA displays verified backend safety findings with their evidence source. Always
          consult your prescribing doctor or pharmacist before changing any medication.
        </span>
      </div>

      <div className="flex flex-wrap gap-2">
        {(['ALL', 'HIGH', 'MODERATE', 'INFO'] as const).map((sev) => (
          <button
            key={sev}
            type="button"
            onClick={() => setSeverityFilter(sev)}
            className={`px-3.5 py-2 rounded-xl text-xs font-semibold border transition-colors cursor-pointer ${
              severityFilter === sev
                ? 'bg-[#07152E] text-white border-[#07152E]'
                : 'bg-white text-[#5C718C] border-[#DCE7F5] hover:border-[#2879E8]'
            }`}
          >
            {sev === 'ALL' ? 'All Severities' : sev}
          </button>
        ))}
      </div>

      {filtered.length === 0 ? (
        <EmptyState
          title="No safety alerts in this category"
          description="No alerts match the selected severity filter."
          icon={<ShieldAlert size={22} />}
        />
      ) : (
        <div className="space-y-4">
          {filtered.map((alert) => (
            <Card key={alert.id} variant="elevated" className="space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge
                      tone={
                        alert.severity === 'HIGH'
                          ? 'red'
                          : alert.severity === 'MODERATE'
                          ? 'amber'
                          : 'blue'
                      }
                    >
                      {alert.severity} SEVERITY
                    </Badge>
                    <Badge tone="slate">{alert.category}</Badge>
                  </div>
                  <h2 className="text-base font-bold text-[#07152E] pt-1">
                    {alert.title}
                  </h2>
                </div>
                <Badge
                  tone={
                    alert.reviewStatus === 'Resolved'
                      ? 'green'
                      : alert.reviewStatus === 'Acknowledged by Doctor'
                      ? 'blue'
                      : 'amber'
                  }
                >
                  {alert.reviewStatus}
                </Badge>
              </div>

              <div className="flex flex-wrap gap-2">
                {alert.involvedMedicines.map((med) => (
                  <span
                    key={med}
                    className="px-2.5 py-1 rounded-lg bg-[#F3F8FF] border border-[#DCE7F5] text-xs font-semibold text-[#0F2544]"
                  >
                    {med}
                  </span>
                ))}
              </div>

              <p className="text-sm text-[#4A6280] leading-relaxed">
                {alert.reason}
              </p>

              <div className="pt-3 border-t border-[#EDF3FA] flex flex-wrap items-center justify-between gap-2 text-xs text-[#6B84A3]">
                <span className="inline-flex items-center gap-1.5">
                  <BookOpen size={14} className="text-[#2879E8]" />
                  Evidence: <strong className="text-[#344E70]">{alert.evidenceSource}</strong>
                </span>
                <span>Detected {formatDate(alert.detectedAt)}</span>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
