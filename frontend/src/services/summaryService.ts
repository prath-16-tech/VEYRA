import { apiClient, USE_MOCK_API } from './apiClient';
import type { AIHealthSummary } from '../types';
import { analyzeDemoPatient } from './demoIntelligenceService';

const MOCK_SUMMARY: AIHealthSummary = {
  generatedAt: '2026-12-16T08:45:00Z',
  patientName: 'Aarav Kulkarni',
  english: {
    overview:
      'Based on your 2 verified medical records from Nov–Dec 2026, respiratory maintenance therapy is active with Budesonide/Formoterol, glycemic control (HbA1c 5.3%) is within the normal range, and Vitamin D3 (21.4 ng/mL) is being supplemented.',
    keyFindings: [
      'Asthma maintenance inhaler regimen confirmed from Nov 28 pulmonology follow-up.',
      'HbA1c at 5.3% indicates normal three-month average blood glucose.',
      '25-Hydroxy Vitamin D at 21.4 ng/mL is below the 30 ng/mL reference threshold; weekly supplementation is active.',
      'One clinic prescription from Dec 15 is awaiting your human verification before inclusion.',
    ],
    labExplanations: [
      {
        test: '25-Hydroxy Vitamin D',
        value: '21.4 ng/mL',
        explanation:
          'Measures stored Vitamin D levels. Values between 20–29 ng/mL are commonly classified as insufficient; your verified prescription includes weekly Cholecalciferol.',
      },
      {
        test: 'HbA1c',
        value: '5.3 %',
        explanation:
          'Reflects average blood sugar over the past 2–3 months. A value below 5.7% falls in the normal non-diabetic range.',
      },
    ],
    medicationHistory: [
      'Budesonide + Formoterol 200/6 mcg — Twice daily (Active)',
      'Cholecalciferol 60,000 IU — Once weekly (Active)',
      'Montelukast 10 mg — 15-day course (Completed)',
    ],
  },
  hindi: {
    overview:
      'नवंबर–दिसंबर 2026 के आपके 2 सत्यापित मेडिकल रिकॉर्ड के आधार पर, अस्थमा के लिए Budesonide/Formoterol इनहेलर सक्रिय है, HbA1c (5.3%) सामान्य सीमा में है, और विटामिन D3 (21.4 ng/mL) के लिए सप्लीमेंट चल रहा है।',
    keyFindings: [
      '28 नवंबर के पल्मोनोलॉजी फॉलो-अप से इनहेलर उपचार सत्यापित है।',
      'HbA1c 5.3% सामान्य तीन-मासिक ब्लड शुगर स्तर दर्शाता है।',
      '25-हाइड्रॉक्सी विटामिन D (21.4 ng/mL) 30 ng/mL के लक्ष्य से कम है; साप्ताहिक सप्लीमेंट सक्रिय है।',
      '15 दिसंबर का एक क्लिनिक पर्चा अभी आपकी समीक्षा के लिए लंबित है।',
    ],
    labExplanations: [
      {
        test: '25-Hydroxy Vitamin D',
        value: '21.4 ng/mL',
        explanation:
          'यह शरीर में विटामिन D के स्तर को मापता है। 30 ng/mL से कम स्तर को अपर्याप्त माना जाता है, जिसके लिए साप्ताहिक सप्लीमेंट दिया गया है।',
      },
      {
        test: 'HbA1c',
        value: '5.3 %',
        explanation:
          'यह पिछले 2–3 महीनों के औसत ब्लड शुगर को दर्शाता है। 5.7% से कम मान सामान्य श्रेणी में आता है।',
      },
    ],
    medicationHistory: [
      'Budesonide + Formoterol 200/6 mcg — दिन में दो बार (सक्रिय)',
      'Cholecalciferol 60,000 IU — सप्ताह में एक बार (सक्रिय)',
      'Montelukast 10 mg — 15 दिन का कोर्स (पूर्ण)',
    ],
  },
  citations: [
    {
      statement: 'Maintenance inhaler regimen & Montelukast course',
      sourceDocumentId: 'doc_101',
      sourceDocumentTitle: 'Pulmonology Follow-up Prescription',
      date: '2026-11-28',
    },
    {
      statement: '25-Hydroxy Vitamin D (21.4 ng/mL) & HbA1c (5.3%)',
      sourceDocumentId: 'doc_102',
      sourceDocumentTitle: 'Comprehensive Metabolic & Vitamin Panel',
      date: '2026-12-06',
    },
  ],
  disclaimer:
    'This summary is generated strictly from verified records for informational clarity. It is not a medical diagnosis or prescription.',
};
void MOCK_SUMMARY;

export const summaryService = {
  async getHealthSummary(): Promise<AIHealthSummary> {
    if (!USE_MOCK_API) {
      const { data } = await apiClient.get<AIHealthSummary>('/summary');
      return data;
    }
    return (await analyzeDemoPatient()).summary;
  },
};
