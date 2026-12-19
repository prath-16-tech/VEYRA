export type ChatSender = 'user' | 'assistant';

export interface ChatMessage {
  id: string;
  sender: ChatSender;
  text: string;
  timestamp: string;
  isDemo?: boolean;
  isError?: boolean;
}

export interface ChatPromptSuggestion {
  id: string;
  label: string;
  prompt: string;
}
