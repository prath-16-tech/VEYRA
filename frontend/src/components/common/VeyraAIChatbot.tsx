import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from 'react';
import {
  Info,
  Minimize2,
  Maximize2,
  Send,
  Sparkles,
  X,
} from 'lucide-react';
import { useLocation } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import {
  VEYRA_SUGGESTED_PROMPTS,
  veyraAIService,
} from '../../services/veyraAI';
import type { ChatMessage } from '../../types';
import { formatTime } from '../../utils/formatters';
import './VeyraAIChatbot.css';

const INITIAL_MESSAGE: ChatMessage = {
  id: 'welcome-1',
  sender: 'assistant',
  text: 'Hi! I’m VEYRA Assistant (Demo Mode). Ask how VEYRA organizes medical records, verifies OCR extractions, checks medicine safety, or manages doctor consent.\n\nI provide informational guidance only and do not diagnose or prescribe.',
  timestamp: new Date().toISOString(),
  isDemo: true,
};

export function VeyraAIChatbot() {
  const [isOpen, setIsOpen] = useState(false);
  const [isMinimized, setIsMinimized] = useState(false);
  const [showTooltip, setShowTooltip] = useState(true);
  const [messages, setMessages] = useState<ChatMessage[]>([INITIAL_MESSAGE]);
  const [input, setInput] = useState('');
  const [isTyping, setIsTyping] = useState(false);

  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const location = useLocation();
  const { user } = useAuth();

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isTyping, isOpen]);

  useEffect(() => {
    if (isOpen && !isMinimized) {
      inputRef.current?.focus();
    }
  }, [isOpen, isMinimized]);

  const sendPrompt = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || isTyping) return;

    const userMsg: ChatMessage = {
      id: `usr-${Date.now()}`,
      sender: 'user',
      text: trimmed,
      timestamp: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, userMsg]);
    setInput('');
    setIsTyping(true);

    try {
      const reply = await veyraAIService.sendMessage(trimmed, {
        role: user?.role ?? 'GUEST',
        route: location.pathname,
      });

      const aiMsg: ChatMessage = {
        id: `ai-${Date.now()}`,
        sender: 'assistant',
        text: reply.text,
        timestamp: new Date().toISOString(),
        isDemo: reply.isDemo,
      };
      setMessages((prev) => [...prev, aiMsg]);
    } catch (err) {
      const errorMsg: ChatMessage = {
        id: `err-${Date.now()}`,
        sender: 'assistant',
        text:
          err instanceof Error
            ? `Unable to reach VEYRA assistant: ${err.message}`
            : 'Unable to reach VEYRA assistant right now.',
        timestamp: new Date().toISOString(),
        isError: true,
      };
      setMessages((prev) => [...prev, errorMsg]);
    } finally {
      setIsTyping(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void sendPrompt(input);
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Escape') {
      setIsOpen(false);
    }
  };

  if (!isOpen) {
    return (
      <div className="veyra-chat-launcher-wrap">
        {showTooltip && (
          <div className="veyra-chat-tooltip">
            <span>Ask VEYRA Assistant</span>
            <button
              type="button"
              onClick={() => setShowTooltip(false)}
              aria-label="Dismiss assistant tooltip"
              className="text-[#8AB4E8] hover:text-white cursor-pointer"
            >
              <X size={13} />
            </button>
          </div>
        )}
        <button
          type="button"
          onClick={() => {
            setIsOpen(true);
            setIsMinimized(false);
            setShowTooltip(false);
          }}
          aria-label="Open VEYRA AI Assistant"
          className="veyra-chat-launcher"
        >
          <span className="veyra-chat-launcher-ring" />
          <span className="veyra-chat-status-dot" />
          <Sparkles size={25} />
        </button>
      </div>
    );
  }

  return (
    <aside
      className={`veyra-chat-window ${isMinimized ? 'minimized' : ''}`}
      aria-label="VEYRA AI Assistant"
    >
      {/* Header */}
      <div className="px-4 py-3.5 bg-gradient-to-r from-[#07152E] via-[#0C234A] to-[#133873] text-white flex items-center justify-between gap-3 shrink-0">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="w-9 h-9 rounded-xl bg-white/10 border border-[#55C8FF]/40 flex items-center justify-center text-[#55C8FF] shrink-0">
            <Sparkles size={18} />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-bold truncate">VEYRA Assistant</h2>
              <span className="px-1.5 py-0.5 rounded bg-[#55C8FF]/20 text-[#8FE0FF] text-[10px] font-semibold">
                Demo Mode
              </span>
            </div>
            <p className="text-[11px] text-[#A8C4E6] truncate">
              Informational guide • Not medical advice
            </p>
          </div>
        </div>

        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => setIsMinimized((m) => !m)}
            aria-label={isMinimized ? 'Expand chat' : 'Minimize chat'}
            className="p-1.5 rounded-lg text-[#B9D2F0] hover:text-white hover:bg-white/10 transition-colors cursor-pointer"
          >
            {isMinimized ? <Maximize2 size={15} /> : <Minimize2 size={15} />}
          </button>
          <button
            type="button"
            onClick={() => setIsOpen(false)}
            aria-label="Close chat"
            className="p-1.5 rounded-lg text-[#B9D2F0] hover:text-white hover:bg-white/10 transition-colors cursor-pointer"
          >
            <X size={16} />
          </button>
        </div>
      </div>

      {!isMinimized && (
        <>
          {/* Safety Banner */}
          <div className="px-4 py-2 bg-[#EEF5FF] border-b border-[#DCE7F5] flex items-center gap-2 text-[11px] text-[#284870]">
            <Info size={13} className="text-[#2879E8] shrink-0" />
            <span>
              Informational assistant only — never diagnoses or prescribes.
            </span>
          </div>

          {/* Messages */}
          <div className="flex-1 overflow-y-auto p-4 space-y-3 bg-[#F8FBFF]">
            {messages.map((msg) => {
              const isUser = msg.sender === 'user';
              return (
                <div
                  key={msg.id}
                  className={`flex flex-col ${
                    isUser ? 'items-end' : 'items-start'
                  }`}
                >
                  <div
                    className={`max-w-[85%] rounded-2xl px-3.5 py-2.5 text-[13px] leading-relaxed whitespace-pre-line ${
                      isUser
                        ? 'bg-gradient-to-br from-[#1559C5] to-[#2879E8] text-white rounded-br-sm shadow-sm'
                        : msg.isError
                        ? 'bg-red-50 border border-red-200 text-red-800 rounded-bl-sm'
                        : 'bg-white border border-[#DCE7F5] text-[#0F2544] rounded-bl-sm shadow-[0_4px_14px_rgba(10,34,72,0.04)]'
                    }`}
                  >
                    {msg.text}
                  </div>
                  <span className="mt-1 px-1 text-[10px] text-[#7A90AC]">
                    {formatTime(msg.timestamp)}
                    {msg.isDemo && !isUser ? ' • Demo' : ''}
                  </span>
                </div>
              );
            })}

            {isTyping && (
              <div className="flex items-start">
                <div className="rounded-2xl rounded-bl-sm bg-white border border-[#DCE7F5] px-4 py-2.5">
                  <div className="veyra-typing-dots" aria-label="Assistant typing">
                    <span />
                    <span />
                    <span />
                  </div>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Suggested Prompts */}
          <div className="px-3.5 py-2 bg-white border-t border-[#E6EFFA] flex gap-1.5 overflow-x-auto">
            {VEYRA_SUGGESTED_PROMPTS.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => void sendPrompt(item.prompt)}
                disabled={isTyping}
                className="shrink-0 px-2.5 py-1.5 rounded-full bg-[#EFF6FF] hover:bg-[#DCEBFF] text-[#1559C5] text-[11px] font-semibold border border-[#CFE2FA] transition-colors cursor-pointer disabled:opacity-50"
              >
                {item.label}
              </button>
            ))}
          </div>

          {/* Input */}
          <form
            onSubmit={handleSubmit}
            className="p-3 bg-white border-t border-[#DCE7F5] flex items-center gap-2"
          >
            <input
              ref={inputRef}
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask about VEYRA features..."
              className="flex-1 h-10 px-3.5 rounded-xl bg-[#F4F8FF] border border-[#D4E2F4] text-sm text-[#0F2544] placeholder:text-[#849AB5] focus:outline-none focus:border-[#2879E8]"
            />
            <button
              type="submit"
              disabled={!input.trim() || isTyping}
              aria-label="Send message"
              className="w-10 h-10 rounded-xl bg-[#2879E8] hover:bg-[#1559C5] disabled:opacity-45 text-white flex items-center justify-center transition-colors cursor-pointer shrink-0"
            >
              <Send size={16} />
            </button>
          </form>
        </>
      )}
    </aside>
  );
}
