import { useEffect, useRef, useState } from 'react';
import {
  ArrowRight,
  Bot,
  CheckCircle2,
  Languages,
  MessageCircle,
  Mic,
  MicOff,
  RotateCcw,
  Send,
  Sparkles,
  Volume2,
  VolumeX,
  X,
} from 'lucide-react';
import { siteConfig } from '../config/siteConfig';
import {
  notifyWhatsAppEnquiryStarted,
  OPEN_CHAT_EVENT,
  selectSolutionForEnquiry,
  sendChatMessage,
} from '../services/contactService';

const LANGUAGE_CONFIGS = {
  mr: {
    code: 'mr',
    label: 'मराठी',
    sublabel: 'Marathi',
    shortLabel: 'मराठी',
    speechLang: 'mr-IN',
    greeting:
      'नमस्कार! **Chetan Business Solutions** मध्ये तुमचे स्वागत आहे.\nतुम्ही येथे **🎤 बोलून** किंवा **टाईप करून** वेबसाईट, मेडिकल/दुकान ऑर्डरिंग पोर्टल, QR व Soundbox, Payment Gateway, AI चॅटबॉट किंवा किंमतीबद्दल विचारू शकता!',
    placeholder: 'मराठीत टाईप करा किंवा 🎤 बोलून विचारा...',
    listeningLabel: 'ऐकत आहे... कृपया मराठीत बोला',
    thinkingLabel: 'उत्तर तयार करत आहे...',
    enquireLabel: 'चौकशी करा',
    speakLabel: 'ऐका',
    stopSpeakLabel: 'थांबवा',
    quickPrompts: [
      'तुम्ही कोणत्या सेवा देता?',
      'मेडिकल / दुकानासाठी वेबसाईट?',
      'किंमत आणि वेळ किती लागेल?',
      'डोमेन आणि होस्टिंग तुम्ही देता का?',
    ],
  },
  hi: {
    code: 'hi',
    label: 'हिन्दी / Hinglish',
    sublabel: 'Hindi',
    shortLabel: 'हिन्दी',
    speechLang: 'hi-IN',
    greeting:
      'नमस्ते! **Chetan Business Solutions** में आपका स्वागत है।\nआप यहाँ **🎤 बोलकर** या **टाइप करके** website, medical/shop portal, QR व Soundbox, Payment Gateway, AI chatbot या pricing के बारे में पूछ सकते हैं!',
    placeholder: 'Hindi/Hinglish में लिखें या 🎤 बोलें...',
    listeningLabel: 'सुन रहा हूँ... कृपया बोलिए',
    thinkingLabel: 'जवाब तैयार हो रहा है...',
    enquireLabel: 'Enquiry करें',
    speakLabel: 'सुनें',
    stopSpeakLabel: 'रोकें',
    quickPrompts: [
      'आप कौन-कौन सी services देते हैं?',
      'Medical / Shop website चाहिए',
      'Pricing और time कितना लगेगा?',
      'क्या Domain और Hosting आप handle करते हैं?',
    ],
  },
  en: {
    code: 'en',
    label: 'English',
    sublabel: 'English',
    shortLabel: 'EN',
    speechLang: 'en-IN',
    greeting:
      'Hello! Welcome to **Chetan Business Solutions**.\nYou can **🎤 speak** or **type** to ask about websites, medical/shop portals, QR & Soundbox, Payment Gateway, AI chatbots, pricing, or share your mobile number for a quick callback!',
    placeholder: 'Type or tap 🎤 to speak...',
    listeningLabel: 'Listening... please speak',
    thinkingLabel: 'Thinking...',
    enquireLabel: 'Enquire Now',
    speakLabel: 'Listen',
    stopSpeakLabel: 'Stop',
    quickPrompts: [
      'What solutions do you offer?',
      'Medical / Shop website?',
      'Pricing & timeline?',
      'Do you handle domain & hosting?',
    ],
  },
};

const LANGUAGE_ORDER = ['mr', 'hi', 'en'];

function getSpeechRecognitionCtor() {
  if (typeof window === 'undefined') return null;
  return window.SpeechRecognition || window.webkitSpeechRecognition || null;
}

function stripMarkdownForSpeech(text) {
  return String(text || '')
    .replace(/\*\*([^*]+)\*\*/g, '$1')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/[•*#]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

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

  const [isOpen, setIsOpen] = useState(false);
  const [selectedLang, setSelectedLang] = useState(null);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [assistantMode, setAssistantMode] = useState(null);
  const [messages, setMessages] = useState([]);
  const [isListening, setIsListening] = useState(false);
  const [voiceNotice, setVoiceNotice] = useState('');
  const [speakingMsgId, setSpeakingMsgId] = useState(null);

  const listEndRef = useRef(null);
  const inputRef = useRef(null);
  const recognitionRef = useRef(null);
  const spokenTranscriptRef = useRef('');

  const speechSupported = Boolean(getSpeechRecognitionCtor());
  const ttsSupported =
    typeof window !== 'undefined' && 'speechSynthesis' in window;
  const activeLangCfg = LANGUAGE_CONFIGS[selectedLang || 'en'];

  useEffect(() => {
    if (isOpen) {
      listEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, loading, isOpen, selectedLang, isListening]);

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
    if (selectedLang) {
      inputRef.current?.focus();
    }
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen, selectedLang]);

  // Cleanup speech recognition & TTS on unmount or close
  useEffect(() => {
    if (!isOpen) {
      try {
        recognitionRef.current?.stop();
      } catch {
        // ignore
      }
      setIsListening(false);
      if (ttsSupported) {
        window.speechSynthesis.cancel();
        setSpeakingMsgId(null);
      }
    }
  }, [isOpen, ttsSupported]);

  if (!chatbot?.enabled) {
    return null;
  }

  const stopSpeaking = () => {
    if (ttsSupported) {
      window.speechSynthesis.cancel();
    }
    setSpeakingMsgId(null);
  };

  const handleToggleSpeak = (msg) => {
    if (!ttsSupported) return;
    if (speakingMsgId === msg.id) {
      stopSpeaking();
      return;
    }
    stopSpeaking();
    const utterance = new SpeechSynthesisUtterance(
      stripMarkdownForSpeech(msg.content),
    );
    utterance.lang = activeLangCfg.speechLang;
    utterance.rate = 0.98;
    utterance.onend = () => setSpeakingMsgId(null);
    utterance.onerror = () => setSpeakingMsgId(null);
    setSpeakingMsgId(msg.id);
    window.speechSynthesis.speak(utterance);
  };

  const handleSelectLanguage = (langCode) => {
    const cfg = LANGUAGE_CONFIGS[langCode] || LANGUAGE_CONFIGS.en;
    stopSpeaking();
    setVoiceNotice('');
    setSelectedLang(langCode);
    setMessages((prev) => {
      const welcomeMsg = {
        id: `welcome-${langCode}-${Date.now()}`,
        role: 'assistant',
        isWelcome: true,
        content: cfg.greeting,
        suggestions: cfg.quickPrompts,
        suggestedSolution: null,
        whatsappUrl: null,
        leadCaptured: false,
        leadReferenceId: null,
      };
      // If starting fresh or only welcome exists, replace cleanly; mid-chat, append confirmation
      if (prev.length === 0 || (prev.length === 1 && prev[0].isWelcome)) {
        return [welcomeMsg];
      }
      return [...prev, welcomeMsg];
    });
    setTimeout(() => inputRef.current?.focus(), 80);
  };

  const handleSend = async (rawText, overrideLang = null) => {
    const trimmed = String(rawText || '').trim();
    if (!trimmed || loading) {
      return;
    }

    stopSpeaking();
    setVoiceNotice('');

    // Auto-pick language if user started typing before tapping one of the 3 buttons
    let effectiveLang = overrideLang || selectedLang;
    if (!effectiveLang) {
      effectiveLang = /[\u0900-\u097F]/.test(trimmed) ? 'mr' : 'en';
      setSelectedLang(effectiveLang);
    }

    const userTurn = {
      id: `u-${Date.now()}`,
      role: 'user',
      content: trimmed,
    };

    const historyForApi = messages
      .filter((item) => !item.isWelcome)
      .map((item) => ({ role: item.role, content: item.content }));

    setMessages((prev) => [...prev, userTurn]);
    setInput('');
    setLoading(true);

    try {
      const result = await sendChatMessage(
        { message: trimmed, history: historyForApi, language: effectiveLang },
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
      const fallbackCfg = LANGUAGE_CONFIGS[effectiveLang] || LANGUAGE_CONFIGS.en;
      setMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}`,
          role: 'assistant',
          content:
            error?.message ||
            'Unable to reach the assistant right now. Please use the Contact form or WhatsApp button.',
          suggestions: fallbackCfg.quickPrompts,
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleToggleVoice = () => {
    if (loading) return;

    if (isListening) {
      try {
        recognitionRef.current?.stop();
      } catch {
        // ignore
      }
      setIsListening(false);
      return;
    }

    const SpeechRecognition = getSpeechRecognitionCtor();
    if (!SpeechRecognition) {
      setVoiceNotice(
        'Voice typing is not supported in this browser. Please use Chrome/Edge or type below.',
      );
      return;
    }

    stopSpeaking();
    setVoiceNotice('');

    // Default to Marathi if user taps mic before choosing language
    const voiceLangCode = selectedLang || 'mr';
    if (!selectedLang) {
      handleSelectLanguage(voiceLangCode);
    }
    const voiceCfg = LANGUAGE_CONFIGS[voiceLangCode] || LANGUAGE_CONFIGS.mr;

    const recognition = new SpeechRecognition();
    recognition.lang = voiceCfg.speechLang;
    recognition.interimResults = true;
    recognition.continuous = false;
    recognition.maxAlternatives = 1;
    spokenTranscriptRef.current = '';

    recognition.onstart = () => {
      setIsListening(true);
    };

    recognition.onresult = (event) => {
      let transcript = '';
      for (let i = 0; i < event.results.length; i += 1) {
        transcript += event.results[i][0]?.transcript || '';
      }
      const cleaned = transcript.trim();
      spokenTranscriptRef.current = cleaned;
      setInput(cleaned);
    };

    recognition.onerror = (event) => {
      setIsListening(false);
      if (event.error === 'not-allowed' || event.error === 'service-not-allowed') {
        setVoiceNotice(
          voiceLangCode === 'mr'
            ? 'माईक परवानगी नाकारली आहे — कृपया ब्राउझरमध्ये Microphone Allow करा किंवा टाईप करा.'
            : voiceLangCode === 'hi'
              ? 'Mic permission बंद है — कृपया browser में Microphone Allow करें या टाइप करें।'
              : 'Microphone permission was blocked. Please allow mic access in your browser or type below.',
        );
      } else if (event.error !== 'no-speech' && event.error !== 'aborted') {
        setVoiceNotice(
          voiceLangCode === 'mr'
            ? 'आवाज स्पष्ट ऐकू आला नाही. कृपया पुन्हा प्रयत्न करा किंवा टाईप करा.'
            : voiceLangCode === 'hi'
              ? 'आवाज़ साफ़ नहीं सुनी गई। कृपया फिर से बोलें या टाइप करें।'
              : 'Could not hear clearly. Please try speaking again or type your message.',
        );
      }
    };

    recognition.onend = () => {
      setIsListening(false);
      const finalSpoken = spokenTranscriptRef.current.trim();
      spokenTranscriptRef.current = '';
      if (finalSpoken) {
        handleSend(finalSpoken, voiceLangCode);
      }
    };

    recognitionRef.current = recognition;
    try {
      recognition.start();
    } catch {
      setIsListening(false);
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

  const hasConversation = Boolean(selectedLang) || messages.length > 0;

  const handleClearChat = () => {
    if (loading) return;
    stopSpeaking();
    try {
      recognitionRef.current?.stop();
    } catch {
      // ignore
    }
    setIsListening(false);
    setVoiceNotice('');
    setSelectedLang(null);
    setMessages([]);
    setInput('');
  };

  const lastAssistantMsg = [...messages]
    .reverse()
    .find((item) => item.role === 'assistant');
  const activeSuggestions = selectedLang
    ? lastAssistantMsg?.suggestions?.length > 0
      ? lastAssistantMsg.suggestions
      : activeLangCfg.quickPrompts
    : [];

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
                    ? 'Powered by AI • मराठी / हिन्दी / EN'
                    : 'मराठी • हिन्दी / Hinglish • English'}
                </p>
              </div>
            </div>

            <div className="chat-panel__header-actions">
              {hasConversation && (
                <button
                  type="button"
                  className="chat-panel__clear"
                  aria-label="Reset chat and language"
                  title="Reset chat"
                  disabled={loading}
                  onClick={handleClearChat}
                >
                  <RotateCcw size={13} aria-hidden="true" />
                  <span>Reset</span>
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

          {selectedLang && (
            <div className="chat-lang-bar" role="group" aria-label="Switch language">
              <span className="chat-lang-bar__label">
                <Languages size={13} aria-hidden="true" />
                <span>Language:</span>
              </span>
              <div className="chat-lang-bar__pills">
                {LANGUAGE_ORDER.map((code) => {
                  const cfg = LANGUAGE_CONFIGS[code];
                  const active = selectedLang === code;
                  return (
                    <button
                      key={code}
                      type="button"
                      className={`chat-lang-pill ${active ? 'chat-lang-pill--active' : ''}`}
                      disabled={loading}
                      onClick={() => handleSelectLanguage(code)}
                    >
                      {cfg.shortLabel}
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          <div className="chat-messages" aria-live="polite">
            {!selectedLang && messages.length === 0 && (
              <div className="chat-lang-card">
                <p className="chat-lang-card__title">
                  नमस्कार! भाषा निवडा / भाषा चुनें / Choose Language
                </p>
                <p className="chat-lang-card__hint">
                  तुम्ही <strong>बोलून (🎤)</strong> किंवा <strong>टाईप करून</strong> प्रश्न विचारू शकता.
                </p>
                <div className="chat-lang-buttons">
                  {LANGUAGE_ORDER.map((code) => {
                    const cfg = LANGUAGE_CONFIGS[code];
                    return (
                      <button
                        key={code}
                        type="button"
                        className="chat-lang-btn"
                        onClick={() => handleSelectLanguage(code)}
                      >
                        <span className="chat-lang-btn__main">{cfg.label}</span>
                        <span className="chat-lang-btn__sub">{cfg.sublabel}</span>
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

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
                  (msg.suggestedSolution || msg.whatsappUrl || ttsSupported) && (
                    <div className="chat-bubble__actions">
                      {msg.suggestedSolution && (
                        <button
                          type="button"
                          className="chat-action-btn chat-action-btn--primary"
                          onClick={() => handleEnquireSolution(msg.suggestedSolution)}
                        >
                          <span>{activeLangCfg.enquireLabel}</span>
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
                      {ttsSupported && (
                        <button
                          type="button"
                          className={`chat-action-btn chat-action-btn--speak ${
                            speakingMsgId === msg.id ? 'chat-action-btn--speaking' : ''
                          }`}
                          onClick={() => handleToggleSpeak(msg)}
                          title={
                            speakingMsgId === msg.id
                              ? activeLangCfg.stopSpeakLabel
                              : activeLangCfg.speakLabel
                          }
                        >
                          {speakingMsgId === msg.id ? (
                            <VolumeX size={13} aria-hidden="true" />
                          ) : (
                            <Volume2 size={13} aria-hidden="true" />
                          )}
                          <span>
                            {speakingMsgId === msg.id
                              ? activeLangCfg.stopSpeakLabel
                              : activeLangCfg.speakLabel}
                          </span>
                        </button>
                      )}
                    </div>
                  )}
              </div>
            ))}

            {loading && (
              <div className="chat-bubble chat-bubble--assistant chat-bubble--typing">
                {activeLangCfg.thinkingLabel}
              </div>
            )}

            <div ref={listEndRef} />
          </div>

          {isListening && (
            <div className="chat-voice-banner" role="status">
              <span className="chat-voice-dot" aria-hidden="true" />
              <span>{activeLangCfg.listeningLabel}</span>
            </div>
          )}

          {voiceNotice && !isListening && (
            <div className="chat-voice-notice" role="status">
              {voiceNotice}
            </div>
          )}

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
              placeholder={
                selectedLang
                  ? activeLangCfg.placeholder
                  : 'Choose language above, or type / tap 🎤...'
              }
              maxLength={600}
              value={input}
              onChange={(event) => setInput(event.target.value)}
              disabled={loading}
            />
            {speechSupported && (
              <button
                type="button"
                className={`chat-input-bar__mic ${
                  isListening ? 'chat-input-bar__mic--active' : ''
                }`}
                aria-label={isListening ? 'Stop voice input' : 'Speak your question'}
                title={isListening ? 'Stop listening' : 'Speak (Marathi / Hindi / English)'}
                disabled={loading}
                onClick={handleToggleVoice}
              >
                {isListening ? (
                  <MicOff size={16} aria-hidden="true" />
                ) : (
                  <Mic size={16} aria-hidden="true" />
                )}
              </button>
            )}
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
