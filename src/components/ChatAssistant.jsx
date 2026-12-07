import { useEffect, useRef, useState } from 'react';
import { Bot, RotateCcw, Send, Sparkles, X } from 'lucide-react';
import { siteConfig } from '../config/siteConfig';
import { sendChatMessage } from '../services/contactService';

export default function ChatAssistant() {
  const { chatbot, contact } = siteConfig;

  const createWelcomeMessage = () => ({
    id: 'welcome',
    role: 'assistant',
    content: chatbot.greeting,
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

  const hasConversation = messages.length > 1;

  const handleClearChat = () => {
    if (loading) return;
    setMessages([createWelcomeMessage()]);
    setInput('');
    inputRef.current?.focus();
  };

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
                    ? 'Powered by Gemini AI'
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
                {msg.content}
              </div>
            ))}

            {loading && (
              <div className="chat-bubble chat-bubble--assistant chat-bubble--typing">
                Thinking...
              </div>
            )}

            <div ref={listEndRef} />
          </div>

          {messages.length <= 2 && chatbot.quickPrompts?.length > 0 && (
            <div className="chat-chips" aria-label="Suggested questions">
              {chatbot.quickPrompts.map((prompt) => (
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
              placeholder="Ask about solutions, payments..."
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
        aria-label={isOpen ? 'Close AI FAQ assistant' : 'Open AI FAQ assistant'}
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
