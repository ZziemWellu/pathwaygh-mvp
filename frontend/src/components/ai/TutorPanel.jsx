import React, { useEffect, useRef, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import { BookOpenIcon, BotIcon, CalculatorIcon, InfoIcon } from 'lucide-react';
import ReadAloudButton from '../common/ReadAloudButton';
import api from '../../services/api';
import Button from '../ui/Button';

const markdownComponents = {
  p: ({ children }) => <p style={{ margin: '0 0 8px' }}>{children}</p>,
  ul: ({ children }) => <ul style={{ margin: '0 0 8px', paddingLeft: '18px' }}>{children}</ul>,
  ol: ({ children }) => <ol style={{ margin: '0 0 8px', paddingLeft: '18px' }}>{children}</ol>,
  h1: ({ children }) => <div style={{ fontWeight: 'bold', fontSize: '0.9375rem', margin: '4px 0' }}>{children}</div>,
  h2: ({ children }) => <div style={{ fontWeight: 'bold', fontSize: '0.9375rem', margin: '4px 0' }}>{children}</div>,
  h3: ({ children }) => <div style={{ fontWeight: 'bold', fontSize: '0.9375rem', margin: '4px 0' }}>{children}</div>,
  hr: () => <hr style={{ border: 'none', borderTop: '1px solid var(--border)', margin: '8px 0' }} />,
  code: ({ children }) => <code style={{ background: 'var(--surface-sunken)', padding: '1px 4px', borderRadius: '4px', fontSize: '0.9375rem' }}>{children}</code>,
};

// Shown in the panel at all times, even before the server has answered.
const AI_NOTICE_FALLBACK =
  'This is an AI helper, not a person. It can make mistakes, so check with your teacher. Your school can read these conversations.';

const detailMessage = (err) => {
  const detail = err?.response?.data?.detail;
  return detail && typeof detail === 'object' ? detail.message : null;
};

// The AI tutor, opened from a lesson or a practice question ("Stuck? Ask for
// a hint") with that context. There is no floating launcher: pages with no
// learning context don't offer the tutor at all.
const TutorPanel = ({ context = {}, onClose }) => {
  const [status, setStatus] = useState(null);
  const [messages, setMessages] = useState([]);
  const [conversationId, setConversationId] = useState(null);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [blockedMessage, setBlockedMessage] = useState(null);
  const messagesEndRef = useRef(null);

  useEffect(() => {
    let cancelled = false;
    api.get('/api/tutor/status')
      .then((response) => {
        if (cancelled) return;
        setStatus(response.data);
        if (!response.data.available) setBlockedMessage(response.data.message);
      })
      .catch(() => {
        // Let the pupil try; the chat request reports any real problem.
        if (!cancelled) setStatus({ available: true });
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView?.({ behavior: 'smooth' });
  }, [messages]);

  const sendMessage = async () => {
    const text = input.trim();
    if (!text || loading) return;
    setMessages((prev) => [...prev, { role: 'user', content: text }]);
    setInput('');
    setLoading(true);
    try {
      const response = await api.post('/api/tutor/chat', {
        message: text,
        conversation_id: conversationId || undefined,
        subject_id: context.subjectId || undefined,
        lesson_id: context.lessonId ? String(context.lessonId) : undefined,
        question_id: context.questionId || undefined,
        mode: context.mode || 'learn',
      });
      setConversationId(response.data.conversation_id);
      setMessages((prev) => [...prev, {
        role: 'assistant',
        content: response.data.response,
        safeHelp: response.data.safe_help,
        grounded: response.data.grounded,
        computedMath: response.data.computed_math,
      }]);
    } catch (err) {
      const code = err?.response?.status;
      const message = detailMessage(err);
      if ((code === 403 || code === 409) && message) {
        setBlockedMessage(message);
      } else {
        setMessages((prev) => [...prev, { role: 'assistant', content: 'Sorry, the tutor couldn\'t answer just now. Please try again.' }]);
      }
    } finally {
      setLoading(false);
    }
  };

  const notice = status?.notice || AI_NOTICE_FALLBACK;

  return (
    <div
      className="ai-chat-panel"
      role="dialog"
      aria-label="AI tutor"
      style={{
        position: 'fixed',
        background: 'white',
        borderRadius: '16px',
        boxShadow: '0 10px 40px rgba(0,0,0,0.2)',
        display: 'flex',
        flexDirection: 'column',
        zIndex: 1000,
        overflow: 'hidden',
        border: '1px solid var(--border)',
      }}
    >
      <div
        style={{
          padding: '16px 20px',
          background: 'linear-gradient(135deg, var(--primary), var(--primary-light))',
          color: 'white',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <span style={{ fontSize: '1.5rem' }}><BotIcon className="icon-inline" size="1em" aria-hidden="true" /></span>
          <div style={{ fontWeight: 'bold', fontSize: '1rem' }}>AI Tutor</div>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close AI tutor"
          style={{ background: 'none', border: 'none', color: 'white', fontSize: '1.25rem', cursor: 'pointer' }}
        >
          ✕
        </button>
      </div>

      <p
        role="note"
        style={{ margin: 0, padding: '8px 16px', fontSize: '0.8125rem', background: 'var(--info-bg)', color: 'var(--text)', borderBottom: '1px solid var(--border)' }}
      >
        <InfoIcon className="icon-inline" size="1em" aria-hidden="true" /> {notice}
      </p>

      <div style={{ flex: 1, padding: '16px', overflowY: 'auto', background: 'var(--surface-muted)' }}>
        {messages.length === 0 && !blockedMessage && (
          <p style={{ margin: 0, color: 'var(--text-muted)', fontSize: '0.9375rem' }}>
            Tell me which part you&apos;re stuck on, and I&apos;ll give you a hint.
          </p>
        )}
        {messages.map((msg, i) => (
          <div key={i} style={{ display: 'flex', justifyContent: msg.role === 'user' ? 'flex-end' : 'flex-start', marginBottom: '12px' }}>
            <div
              style={{
                maxWidth: '80%',
                padding: '10px 14px',
                borderRadius: '12px',
                background: msg.role === 'user' ? 'var(--primary)' : msg.safeHelp ? 'var(--warning-bg)' : 'white',
                color: msg.role === 'user' ? 'white' : 'var(--text)',
                border: msg.role === 'assistant' ? '1px solid var(--border)' : 'none',
                boxShadow: '0 1px 4px rgba(0,0,0,0.06)',
              }}
            >
              {msg.role === 'assistant' ? (
                <>
                  <ReactMarkdown components={markdownComponents}>{msg.content}</ReactMarkdown>
                  <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '6px', marginTop: '4px' }}>
                    <ReadAloudButton text={msg.content} />
                    {msg.grounded && (
                      <span style={{ fontSize: '0.8125rem', color: 'var(--primary)', background: 'var(--primary-bg)', padding: '2px 8px', borderRadius: '10px' }}>
                        <BookOpenIcon className="icon-inline" size="1em" aria-hidden="true" /> grounded in curriculum
                      </span>
                    )}
                    {msg.computedMath && (
                      <span style={{ fontSize: '0.8125rem', color: 'var(--primary)', background: 'var(--primary-bg)', padding: '2px 8px', borderRadius: '10px' }}>
                        <CalculatorIcon className="icon-inline" size="1em" aria-hidden="true" /> verified: {msg.computedMath.expression} = {msg.computedMath.result}
                      </span>
                    )}
                  </div>
                </>
              ) : (
                msg.content
              )}
            </div>
          </div>
        ))}
        {loading && (
          <div style={{ display: 'flex', justifyContent: 'flex-start', marginBottom: '12px' }} aria-label="The tutor is typing">
            <div style={{ padding: '10px 14px', borderRadius: '12px', background: 'white', border: '1px solid var(--border)', display: 'flex', gap: '4px' }}>
              <span style={{ animation: 'pulse 1.2s infinite 0s' }}>•</span>
              <span style={{ animation: 'pulse 1.2s infinite 0.2s' }}>•</span>
              <span style={{ animation: 'pulse 1.2s infinite 0.4s' }}>•</span>
            </div>
          </div>
        )}
        {blockedMessage && (
          <p role="status" style={{ margin: 0, padding: '12px', borderRadius: '8px', background: 'white', border: '1px solid var(--border)', fontSize: '0.9375rem' }}>
            {blockedMessage}
          </p>
        )}
        <div ref={messagesEndRef} />
      </div>

      {!blockedMessage && (
        <div style={{ padding: '12px 16px', borderTop: '1px solid var(--border)', display: 'flex', gap: '10px', background: 'white' }}>
          <input
            type="text"
            value={input}
            maxLength={2000}
            aria-label="Your question for the tutor"
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && sendMessage()}
            placeholder="What are you stuck on?"
            style={{ flex: 1, padding: '10px 14px', border: '1px solid var(--border)', borderRadius: '8px', outline: 'none', fontSize: '0.9375rem' }}
          />
          <Button onClick={sendMessage} disabled={loading || !input.trim() || !status}>
            Send
          </Button>
        </div>
      )}
    </div>
  );
};

export default TutorPanel;
