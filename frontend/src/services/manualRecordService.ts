import { apiClient, USE_MOCK_API } from './apiClient';
import { currentDemoUserId, readDemoValue, writeDemoValue } from './demoStore';

export interface ManualRecordDraft { record_type: string; title: string; summary: string; clinical_data: Record<string, unknown>; record_date: string }
export const manualRecordService = {
  async create(draft: ManualRecordDraft): Promise<{ id: string; title: string; record_date: string }> {
    if (!USE_MOCK_API) {
      const { data } = await apiClient.post('/records', draft);
      return data;
    }
    const key = `manual-records:${currentDemoUserId() ?? 'pat_01'}`;
    const saved = readDemoValue<Array<ManualRecordDraft & { id: string }>>(key, []);
    const created = { ...draft, id: `demo-manual-${Date.now()}`, clinical_data: { ...draft.clinical_data, provenance: 'patient_entered', patient_confirmed: true, clinical_validation: 'not_claimed' } };
    writeDemoValue(key, [created, ...saved]);
    return { id: created.id, title: created.title, record_date: created.record_date };
  },
};
