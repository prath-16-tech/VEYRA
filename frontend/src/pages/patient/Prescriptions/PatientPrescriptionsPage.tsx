import { useEffect, useState } from 'react';
import { FileText, Pill, Search } from 'lucide-react';
import { prescriptionService } from '../../../services/prescriptionService';
import type { PrescriptionRecord } from '../../../types';
import { formatDate } from '../../../utils/formatters';
import { PageHeader } from '../../../components/common/PageHeader';
import { InsightExperiencePanel } from '../../../components/experience/InsightExperiencePanel';
import { LoadingSpinner } from '../../../components/common/LoadingSpinner';
import { ErrorState } from '../../../components/common/ErrorState';
import { EmptyState } from '../../../components/common/EmptyState';
import { Card } from '../../../components/ui/Card';
import { Badge } from '../../../components/ui/Badge';
import { Input } from '../../../components/ui/Input';

export function PatientPrescriptionsPage() {
  const [prescriptions, setPrescriptions] = useState<PrescriptionRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('ALL');

  const loadPrescriptions = async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await prescriptionService.listPatientPrescriptions();
      setPrescriptions(list);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Failed to load prescriptions.'
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadPrescriptions();
  }, []);

  const filtered = prescriptions.filter((rx) => {
    const matchesStatus =
      statusFilter === 'ALL' || rx.status === statusFilter;
    const q = query.trim().toLowerCase();
    const matchesQuery =
      !q ||
      rx.medicineName.toLowerCase().includes(q) ||
      rx.prescribingDoctor.toLowerCase().includes(q);
    return matchesStatus && matchesQuery;
  });

  if (loading) return <LoadingSpinner label="Loading prescriptions..." fullPage />;
  if (error) return <ErrorState message={error} onRetry={loadPrescriptions} />;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="MEDICATIONS"
        title="My Prescriptions"
        subtitle="Verified medication history with prescribing clinician, dosage, duration, and source document attribution."
      />

      <InsightExperiencePanel kind="prescriptions" />

      <div className="flex flex-col sm:flex-row gap-3 items-stretch sm:items-center justify-between">
        <div className="w-full sm:max-w-xs">
          <Input
            placeholder="Search medicine or doctor..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            leftIcon={<Search size={15} />}
          />
        </div>
        <div className="flex flex-wrap gap-2">
          {['ALL', 'Active', 'Completed', 'Discontinued'].map((status) => (
            <button
              key={status}
              type="button"
              onClick={() => setStatusFilter(status)}
              className={`px-3.5 py-2 rounded-xl text-xs font-semibold border transition-colors cursor-pointer ${
                statusFilter === status
                  ? 'bg-[#07152E] text-white border-[#07152E]'
                  : 'bg-white text-[#5C718C] border-[#DCE7F5] hover:border-[#2879E8]'
              }`}
            >
              {status === 'ALL' ? 'All' : status}
            </button>
          ))}
        </div>
      </div>

      {filtered.length === 0 ? (
        <EmptyState
          title="No matching prescriptions"
          description="Try clearing your search filter or upload a prescription document."
          icon={<Pill size={22} />}
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filtered.map((rx) => (
            <Card key={rx.id} variant="elevated" className="space-y-4">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h2 className="text-base font-bold text-[#07152E]">
                    {rx.medicineName}
                  </h2>
                  <p className="text-xs font-semibold text-[#2879E8]">
                    {rx.strength}
                  </p>
                </div>
                <Badge
                  tone={
                    rx.status === 'Active'
                      ? 'blue'
                      : rx.status === 'Completed'
                      ? 'green'
                      : 'slate'
                  }
                >
                  {rx.status}
                </Badge>
              </div>

              <div className="grid grid-cols-2 gap-3 text-xs bg-[#F7FAFF] p-3.5 rounded-xl border border-[#E6EFFA]">
                <div>
                  <span className="text-[#6B84A3] block">Dosage &amp; Freq</span>
                  <strong className="text-[#0F2544]">
                    {rx.dosage} • {rx.frequency}
                  </strong>
                </div>
                <div>
                  <span className="text-[#6B84A3] block">Duration</span>
                  <strong className="text-[#0F2544]">{rx.duration}</strong>
                </div>
                <div>
                  <span className="text-[#6B84A3] block">Prescribed By</span>
                  <strong className="text-[#0F2544]">
                    {rx.prescribingDoctor}
                  </strong>
                </div>
                <div>
                  <span className="text-[#6B84A3] block">Date</span>
                  <strong className="text-[#0F2544]">
                    {formatDate(rx.date)}
                  </strong>
                </div>
              </div>

              {rx.instructions && (
                <p className="text-xs text-[#4C6482]">
                  <strong>Instructions:</strong> {rx.instructions}
                </p>
              )}

              {rx.sourceDocumentTitle && (
                <div className="pt-2 border-t border-[#EDF3FA] flex items-center gap-2 text-xs text-[#5C718C]">
                  <FileText size={14} className="text-[#2879E8]" />
                  <span>Source: {rx.sourceDocumentTitle}</span>
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
