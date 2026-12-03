import React, { useEffect, useRef, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import { BookOpen, Bot, Calculator, Info, X } from 'lucide-react';
import ReadAloudButton from '../common/ReadAloudButton';
import api from '../../services/api';
import Button from '../ui/Button';

// Headings in a reply are just bold lines: the panel has its own heading.
const Strong = ({ children }) => <p className="strong">{children}</p>;
const markdownComponents = { h1: Strong, h2: Strong, h3: Strong };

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
    <div className="ai-chat-panel tutor" role="dialog" aria-label="AI tutor">
      <div className="tutor__head">
        <h2 className="tutor__title"><Bot size={20} className="icon-inline" aria-hidden="true" /> AI tutor</h2>
        <button type="button" className="btn btn-ghost btn-sm" onClick={onClose} aria-label="Close AI tutor">
          <X size={20} aria-hidden="true" />
        </button>
      </div>

      <p role="note" className="tutor__notice">
        <Info size={14} className="icon-inline" aria-hidden="true" /> {notice}
      </p>

      <div className="tutor__messages">
        {messages.length === 0 && !blockedMessage && (
          <p className="muted">Tell me which part you&apos;re stuck on, and I&apos;ll give you a hint.</p>
        )}
        {messages.map((msg, i) => (
          <div key={i} className={`tutor__message tutor__message--${msg.role === 'user' ? 'pupil' : 'tutor'}${msg.safeHelp ? ' is-safe-help' : ''}`}>
            {msg.role === 'assistant' ? (
              <>
                <ReactMarkdown components={markdownComponents}>{msg.content}</ReactMarkdown>
                <div className="tutor__meta">
                  <ReadAloudButton text={msg.content} />
                  {msg.grounded && (
                    <span className="badge"><BookOpen size={14} className="icon-inline" aria-hidden="true" /> From the course</span>
                  )}
                  {msg.computedMath && (
                    <span className="badge"><Calculator size={14} className="icon-inline" aria-hidden="true" /> Checked: {msg.computedMath.expression} = {msg.computedMath.result}</span>
                  )}
                </div>
              </>
            ) : (
              msg.content
            )}
          </div>
        ))}
        {loading && (
          <p className="muted small" role="status">The tutor is writing…</p>
        )}
        {blockedMessage && (
          <p role="status" className="note">{blockedMessage}</p>
        )}
        <div ref={messagesEndRef} />
      </div>

      {!blockedMessage && (
        <form className="tutor__form" onSubmit={(e) => { e.preventDefault(); sendMessage(); }}>
          <input
            type="text"
            className="form-input"
            value={input}
            maxLength={2000}
            aria-label="Your question for the tutor"
            onChange={(e) => setInput(e.target.value)}
            placeholder="What are you stuck on?"
          />
          <Button type="submit" disabled={loading || !input.trim() || !status}>
            Send
          </Button>
        </form>
      )}
    </div>
  );
};

export default TutorPanel;
