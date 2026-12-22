import { useEffect, useRef, useState } from 'react';
import {
  ArrowRight,
  Bot,
  CheckCircle2,
  MessageCircle,
  RotateCcw,
  Send,
  Sparkles,
  X,
} from 'lucide-react';
import { siteConfig } from '../config/siteConfig';
import {
  notifyWhatsAppEnquiryStarted,
  OPEN_CHAT_EVENT,
  selectSolutionForEnquiry,
  sendChatMessage,
} from '../services/contactService';

/**
 * Safely renders lightweight inline markdown (**bold** and `code`) without raw HTML.
 */
function renderFormattedText(text) {
  const parts = String(text || '').split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((part, index) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return <strong key={index}>{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return (
        <code key={index} className="chat-inline-code">
          {part.slice(1, -1)}
        </code>
      );
    }
    return part;
  });
}

export default function ChatAssistant() {
  const { chatbot, contact } = siteConfig;

  const createWelcomeMessage = () => ({
    id: 'welcome',
    role: 'assistant',
    content: chatbot.greeting,
    suggestions: chatbot.quickPrompts || [],
    suggestedSolution: null,
    whatsappUrl: null,
    leadCaptured: false,
    leadReferenceId: null,
  });

  const [isOpen, setIsOpen] = useState(false);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [assistantMode, setAssistantMode] = useState(null);
  const [messages, setMessages] = useState(() => [createWelcomeMessage()]);

  const listEndRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    if (isOpen) {
      listEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, loading, isOpen]);

  useEffect(() => {
    const handleOpenChat = () => {
      setIsOpen(true);
    };
    window.addEventListener(OPEN_CHAT_EVENT, handleOpenChat);
    return () => window.removeEventListener(OPEN_CHAT_EVENT, handleOpenChat);
  }, []);

  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (event) => {
      if (event.key === 'Escape') {
        setIsOpen(false);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    inputRef.current?.focus();
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen]);

  if (!chatbot?.enabled) {
    return null;
  }

  const handleSend = async (rawText) => {
    const trimmed = String(rawText || '').trim();
    if (!trimmed || loading) {
      return;
    }

    const userTurn = {
      id: `u-${Date.now()}`,
      role: 'user',
      content: trimmed,
    };

    const historyForApi = messages
      .filter((item) => item.id !== 'welcome')
      .map((item) => ({ role: item.role, content: item.content }));

    setMessages((prev) => [...prev, userTurn]);
    setInput('');
    setLoading(true);

    try {
      const result = await sendChatMessage(
        { message: trimmed, history: historyForApi },
        contact,
      );
      setAssistantMode(result.mode);
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: 'assistant',
          content: result.reply,
          suggestions: result.suggestions || [],
          suggestedSolution: result.suggestedSolution || null,
          whatsappUrl: result.whatsappUrl || null,
          leadCaptured: Boolean(result.leadCaptured),
          leadReferenceId: result.leadReferenceId || null,
        },
      ]);
    } catch (error) {
      setMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}`,
          role: 'assistant',
          content:
            error?.message ||
            'Unable to reach the assistant right now. Please use the Contact form or WhatsApp button.',
          suggestions: chatbot.quickPrompts || [],
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (event) => {
    event.preventDefault();
    handleSend(input);
  };

  const handleEnquireSolution = (solutionName) => {
    selectSolutionForEnquiry(solutionName);
    setIsOpen(false);
    const contactEl = document.getElementById('contact');
    contactEl?.scrollIntoView({ behavior: 'smooth' });
  };

  const hasConversation = messages.length > 1;

  const handleClearChat = () => {
    if (loading) return;
    setMessages([createWelcomeMessage()]);
    setInput('');
    inputRef.current?.focus();
  };

  // Show the latest assistant message's dynamic follow-up suggestions
  const lastAssistantMsg = [...messages]
    .reverse()
    .find((item) => item.role === 'assistant');
  const activeSuggestions =
    lastAssistantMsg?.suggestions?.length > 0
      ? lastAssistantMsg.suggestions
      : chatbot.quickPrompts || [];

  return (
    <>
      {isOpen && (
        <div
          className="chat-panel"
          role="dialog"
          aria-label={chatbot.title}
          aria-modal="false"
        >
          <div className="chat-panel__header">
            <div className="chat-panel__title-group">
              <span className="chat-panel__avatar" aria-hidden="true">
                <Bot size={18} />
              </span>
              <div>
                <h3 className="chat-panel__title">{chatbot.title}</h3>
                <p className="chat-panel__subtitle">
                  {assistantMode === 'gemini'
                    ? 'Powered by Gemini RAG AI'
                    : chatbot.subtitle}
                </p>
              </div>
            </div>

            <div className="chat-panel__header-actions">
              {hasConversation && (
                <button
                  type="button"
                  className="chat-panel__clear"
                  aria-label="Clear chat conversation"
                  title="Clear chat"
                  disabled={loading}
                  onClick={handleClearChat}
                >
                  <RotateCcw size={13} aria-hidden="true" />
                  <span>Clear</span>
                </button>
              )}

              <button
                type="button"
                className="icon-btn chat-panel__close"
                aria-label="Close AI assistant"
                onClick={() => setIsOpen(false)}
              >
                <X size={18} aria-hidden="true" />
              </button>
            </div>
          </div>

          <div className="chat-messages" aria-live="polite">
            {messages.map((msg) => (
              <div
                key={msg.id}
                className={`chat-bubble ${
                  msg.role === 'user' ? 'chat-bubble--user' : 'chat-bubble--assistant'
                }`}
              >
                <div>
                  {msg.role === 'assistant'
                    ? renderFormattedText(msg.content)
                    : msg.content}
                </div>

                {msg.role === 'assistant' && msg.leadCaptured && (
                  <div className="chat-lead-badge">
                    <CheckCircle2 size={13} aria-hidden="true" />
                    <span>
                      Enquiry Saved
                      {msg.leadReferenceId ? ` • ${msg.leadReferenceId}` : ''}
                    </span>
                  </div>
                )}

                {msg.role === 'assistant' &&
                  (msg.suggestedSolution || msg.whatsappUrl) && (
                    <div className="chat-bubble__actions">
                      {msg.suggestedSolution && (
                        <button
                          type="button"
                          className="chat-action-btn chat-action-btn--primary"
                          onClick={() => handleEnquireSolution(msg.suggestedSolution)}
                        >
                          <span>Enquire Now</span>
                          <ArrowRight size={13} aria-hidden="true" />
                        </button>
                      )}
                      {msg.whatsappUrl && (
                        <a
                          href={msg.whatsappUrl}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="chat-action-btn chat-action-btn--whatsapp"
                          onClick={notifyWhatsAppEnquiryStarted}
                        >
                          <MessageCircle size={13} aria-hidden="true" />
                          <span>WhatsApp</span>
                        </a>
                      )}
                    </div>
                  )}
              </div>
            ))}

            {loading && (
              <div className="chat-bubble chat-bubble--assistant chat-bubble--typing">
                Thinking...
              </div>
            )}

            <div ref={listEndRef} />
          </div>

          {activeSuggestions.length > 0 && (
            <div className="chat-chips" aria-label="Suggested follow-up questions">
              {activeSuggestions.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  className="chat-chip"
                  disabled={loading}
                  onClick={() => handleSend(prompt)}
                >
                  {prompt}
                </button>
              ))}
            </div>
          )}

          <form className="chat-input-bar" onSubmit={handleSubmit}>
            <label htmlFor="chat-assistant-input" className="sr-only">
              Ask a question
            </label>
            <input
              ref={inputRef}
              id="chat-assistant-input"
              type="text"
              className="chat-input-bar__input"
              placeholder="Ask about solutions, pricing, or share mobile..."
              maxLength={600}
              value={input}
              onChange={(event) => setInput(event.target.value)}
              disabled={loading}
            />
            <button
              type="submit"
              className="chat-input-bar__send"
              aria-label="Send message"
              disabled={loading || !input.trim()}
            >
              <Send size={16} aria-hidden="true" />
            </button>
          </form>
        </div>
      )}

      <button
        type="button"
        className="floating-chat"
        aria-expanded={isOpen}
        aria-label={isOpen ? 'Close AI assistant' : 'Open AI assistant'}
        onClick={() => setIsOpen((prev) => !prev)}
      >
        {isOpen ? (
          <X size={18} aria-hidden="true" />
        ) : (
          <Sparkles size={18} aria-hidden="true" />
        )}
        <span>{chatbot.buttonLabel}</span>
      </button>
    </>
  );
}
