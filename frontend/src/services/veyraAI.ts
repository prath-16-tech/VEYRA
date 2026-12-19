import { apiClient, USE_MOCK_API } from './apiClient';
import type { ChatPromptSuggestion } from '../types';

export const VEYRA_SUGGESTED_PROMPTS: ChatPromptSuggestion[] = [
  {
    id: 'how-works',
    label: 'How does VEYRA work?',
    prompt: 'How does VEYRA work?',
  },
  {
    id: 'upload-records',
    label: 'How do I upload medical records?',
    prompt: 'How do I upload medical records?',
  },
  {
    id: 'medicine-safety',
    label: 'What is medicine safety checking?',
    prompt: 'What is medicine safety checking?',
  },
  {
    id: 'share-doctor',
    label: 'How can I share records with my doctor?',
    prompt: 'How can I share records with my doctor?',
  },
];

const DEMO_KNOWLEDGE_BASE: { keywords: string[]; reply: string }[] = [
  {
    keywords: ['how does veyra', 'work', 'what is veyra'],
    reply:
      'VEYRA connects your medical documents, verified prescriptions, and lab reports into a single structured timeline. You upload records, verify OCR-extracted details, view evidence-backed medicine safety alerts, and share selected categories with doctors through time-bound consent.\n\n(Demo Response — informational only, not medical advice.)',
  },
  {
    keywords: ['upload', 'ocr', 'document', 'scan', 'pdf'],
    reply:
      'Go to Patient Portal → Upload Documents. You can upload a PDF, image, or capture with your camera, choose the document type and date, and preview the file. Extracted medicines and lab values stay in "Pending Review" until you confirm, edit, or reject them.\n\n(Demo Response — informational only.)',
  },
  {
    keywords: ['safety', 'interaction', 'allergy', 'medicine'],
    reply:
      'VEYRA’s Medicine Safety view displays backend-verified alerts for duplicate active ingredients, documented drug interactions, and allergy cross-checks—complete with severity, involved medicines, and evidence source. VEYRA never invents interactions on the frontend.\n\n(Demo Response — consult a qualified clinician for medical decisions.)',
  },
  {
    keywords: ['share', 'doctor', 'consent', 'access', 'revoke'],
    reply:
      'Patients stay in full control. From Patient Portal → Profile & Consent (or the Consent panel), you choose which doctor receives access, pick specific categories (e.g., Prescriptions or Lab Reports), set an expiry duration, and revoke access anytime.\n\n(Demo Response — informational only.)',
  },
  {
    keywords: ['emergency', 'healthpass', 'blood', 'allergy'],
    reply:
      'Emergency HealthPass displays critical details like identity, emergency contact, documented allergies, conditions, and blood group—only when you explicitly choose to make them available.\n\n(Demo Response — informational only.)',
  },
];

export interface VeyraAIReply {
  text: string;
  isDemo: boolean;
}

export const veyraAIService = {
  async sendMessage(
    message: string,
    context?: { role?: string; route?: string }
  ): Promise<VeyraAIReply> {
    if (!USE_MOCK_API) {
      const { data } = await apiClient.post<{ reply: string }>('/ai/chat', {
        message,
        context,
      });
      return { text: data.reply, isDemo: false };
    }

    await new Promise((resolve) => setTimeout(resolve, 650));
    const normalized = message.toLowerCase();

    const matched = DEMO_KNOWLEDGE_BASE.find((entry) =>
      entry.keywords.some((kw) => normalized.includes(kw))
    );

    if (matched) {
      return { text: matched.reply, isDemo: true };
    }

    return {
      text: `I’m VEYRA’s informational assistant (Demo Mode). I can help explain how to upload & verify records, check evidence-backed medicine safety alerts, or manage doctor consent.\n\nNote: I do not diagnose conditions, prescribe medications, or replace professional medical advice.`,
      isDemo: true,
    };
  },
};
