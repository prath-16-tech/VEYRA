import { useEffect, useState } from 'react';
import { FileText, Languages, Sparkles } from 'lucide-react';
import { summaryService } from '../../../services/summaryService';
import type { AIHealthSummary } from '../../../types';
import { formatDate } from '../../../utils/formatters';
import { PageHeader } from '../../../components/common/PageHeader';
import { LoadingSpinner } from '../../../components/common/LoadingSpinner';
import { ErrorState } from '../../../components/common/ErrorState';
import { Card } from '../../../components/ui/Card';
import { Badge } from '../../../components/ui/Badge';
import { InsightExperiencePanel } from '../../../components/experience/InsightExperiencePanel';

export function HealthSummaryPage() {
  const [summary, setSummary] = useState<AIHealthSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lang, setLang] = useState<'english' | 'hindi'>('english');

  const loadSummary = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await summaryService.getHealthSummary();
      setSummary(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to load AI health summary.'
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadSummary();
  }, []);

  if (loading) return <LoadingSpinner label="Preparing AI health summary..." fullPage />;
  if (error || !summary) {
    return (
      <ErrorState
        message={error ?? 'Summary unavailable.'}
        onRetry={loadSummary}
      />
    );
  }

  const content = summary[lang];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="INTELLIGENT CLARITY"
        title="AI Health Summary"
        subtitle="Structured summary generated from your verified medical records, with direct source document references."
        actions={
          <div className="inline-flex rounded-xl bg-white border border-[#D4E2F4] p-1">
            <button
              type="button"
              onClick={() => setLang('english')}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer transition-colors ${
                lang === 'english'
                  ? 'bg-[#07152E] text-white'
                  : 'text-[#5C718C] hover:text-[#07152E]'
              }`}
            >
              <Languages size={14} />
              English
            </button>
            <button
              type="button"
              onClick={() => setLang('hindi')}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer transition-colors ${
                lang === 'hindi'
                  ? 'bg-[#07152E] text-white'
                  : 'text-[#5C718C] hover:text-[#07152E]'
              }`}
            >
              हिंदी (Hindi)
            </button>
          </div>
        }
      />

      <InsightExperiencePanel kind="summary" />

      <Card variant="navy" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#63C9F5]">
            <Sparkles size={15} />
            Verified History Overview
          </span>
          <span className="text-xs text-[#A8C4E6]">
            Updated {formatDate(summary.generatedAt)}
          </span>
        </div>
        <p className="text-sm sm:text-base text-white/95 leading-relaxed">
          {content.overview}
        </p>
        <p className="text-xs text-[#9BB6D9] pt-2 border-t border-white/10">
          {summary.disclaimer}
        </p>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Card className="lg:col-span-6 space-y-4">
          <h2 className="text-base font-bold text-[#07152E]">
            {lang === 'english' ? 'Key Verified Findings' : 'मुख्य सत्यापित निष्कर्ष'}
          </h2>
          <ul className="space-y-2.5 text-sm text-[#344E70]">
            {content.keyFindings.map((item) => (
              <li
                key={item}
                className="p-3 rounded-xl bg-[#F7FAFF] border border-[#E4EEF9]"
              >
                {item}
              </li>
            ))}
          </ul>
        </Card>

        <Card className="lg:col-span-6 space-y-4">
          <h2 className="text-base font-bold text-[#07152E]">
            {lang === 'english'
              ? 'Confirmed Medication History'
              : 'सत्यापित दवाओं का इतिहास'}
          </h2>
          <ul className="space-y-2.5 text-sm text-[#344E70]">
            {content.medicationHistory.map((med) => (
              <li
                key={med}
                className="p-3 rounded-xl bg-[#F7FAFF] border border-[#E4EEF9] font-medium"
              >
                {med}
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <Card className="space-y-4">
        <h2 className="text-base font-bold text-[#07152E]">
          {lang === 'english' ? 'Lab Result Explanations' : 'लैब रिपोर्ट व्याख्या'}
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {content.labExplanations.map((lab) => (
            <div
              key={lab.test}
              className="p-4 rounded-2xl bg-[#F7FAFF] border border-[#DCE7F5] space-y-2"
            >
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-sm font-bold text-[#07152E]">{lab.test}</h3>
                <Badge tone="blue">{lab.value}</Badge>
              </div>
              <p className="text-xs text-[#5C718C] leading-relaxed">
                {lab.explanation}
              </p>
            </div>
          ))}
        </div>
      </Card>

      <Card className="space-y-3">
        <h2 className="text-base font-bold text-[#07152E]">
          Source Document References
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {summary.citations.map((c) => (
            <div
              key={c.sourceDocumentId}
              className="p-3.5 rounded-xl bg-[#F8FBFF] border border-[#DCE7F5] flex items-start gap-3"
            >
              <FileText size={16} className="text-[#2879E8] shrink-0 mt-0.5" />
              <div className="text-xs">
                <p className="font-bold text-[#07152E]">
                  {c.sourceDocumentTitle}
                </p>
                <p className="text-[#5C718C] mt-0.5">{c.statement}</p>
                <p className="text-[#7A90AC] mt-1">{formatDate(c.date)}</p>
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
