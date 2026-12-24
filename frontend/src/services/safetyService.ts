import { apiClient, USE_MOCK_API } from './apiClient';
import type { MedicineSafetyAlert } from '../types';
import { analyzeDemoPatient } from './demoIntelligenceService';

const MOCK_SAFETY_ALERTS: MedicineSafetyAlert[] = [
  {
    id: 'alert_01',
    severity: 'HIGH',
    category: 'Allergy cross-check',
    title: 'Beta-Lactam / Penicillin Class Cross-Check',
    involvedMedicines: ['Amoxicillin (historical flag)', 'Penicillin allergy profile'],
    reason:
      'Your verified allergy profile lists Penicillin hypersensitivity. Backend safety rules flag any beta-lactam antibiotic before dispensing.',
    evidenceSource: 'Patient Allergy Profile + Verified Clinical Knowledge Base',
    reviewStatus: 'Acknowledged by Doctor',
    detectedAt: '2026-12-06T10:15:00Z',
  },
  {
    id: 'alert_02',
    severity: 'MODERATE',
    category: 'Duplicate active ingredients',
    title: 'Potential Duplicate Antipyretic / Acetaminophen Check',
    involvedMedicines: ['Paracetamol 650 mg', 'Combination Cold Tablet (pending OCR)'],
    reason:
      'Two records reference acetaminophen-containing formulations within the same active window. Verify exact strength during OCR review.',
    evidenceSource: 'Active Ingredient Normalization Service',
    reviewStatus: 'Pending Review',
    detectedAt: '2026-12-15T14:15:00Z',
  },
  {
    id: 'alert_03',
    severity: 'INFO',
    category: 'Documented drug interactions',
    title: 'Vitamin D3 & Corticosteroid Inhaler Monitoring',
    involvedMedicines: ['Cholecalciferol 60,000 IU', 'Budesonide + Formoterol'],
    reason:
      'Long-term inhaled corticosteroid use can subtly affect bone mineral balance; periodic Vitamin D monitoring is noted as supportive.',
    evidenceSource: 'Pharmacotherapy Reference Monograph',
    reviewStatus: 'Resolved',
    detectedAt: '2026-12-08T09:30:00Z',
  },
];
void MOCK_SAFETY_ALERTS;

export const safetyService = {
  async listSafetyAlerts(): Promise<MedicineSafetyAlert[]> {
    if (!USE_MOCK_API) {
      const { data } = await apiClient.get<MedicineSafetyAlert[]>(
        '/safety/alerts'
      );
      return data;
    }
    return (await analyzeDemoPatient()).safetyAlerts;
  },
};
