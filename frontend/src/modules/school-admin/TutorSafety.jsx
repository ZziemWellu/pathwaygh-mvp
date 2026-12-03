import React, { useCallback, useEffect, useState } from 'react';
import { ShieldAlert } from 'lucide-react';
import api, { extractErrorMessage } from '../../services/api';
import { formatDate } from '../../utils/date';
import Button from '../../components/ui/Button';

const LEVEL_LABELS = { red: 'Red', yellow: 'Yellow', none: 'None' };
const CATEGORY_LABELS = {
  self_harm: 'possible self-harm',
  abuse: 'possible abuse',
  sexual_content: 'sexual content',
  bullying: 'bullying',
  distress: 'distress',
  personal_contact: 'contact details',
  provider_blocked: 'declined by the AI service',
};

// Red and yellow are named in words, so the level never rests on colour.
const LevelBadge = ({ level }) => <span className={`badge badge--${level === 'red' ? 'not-passed' : 'plain'}`}>{LEVEL_LABELS[level]}</span>;

// AI tutor flags and conversations. A school admin sees only their own
// school's pupils (the server scopes it); a platform admin sees everyone.
const TutorSafety = ({ title = 'AI tutor safety' }) => {
  const [flags, setFlags] = useState([]);
  const [conversations, setConversations] = useState([]);
  const [open, setOpen] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    try {
      const [flagsRes, convRes] = await Promise.all([
        api.get('/api/tutor/flags'),
        api.get('/api/tutor/transcripts'),
      ]);
      setFlags(flagsRes.data.flags || []);
      setConversations(convRes.data.conversations || []);
      setError('');
    } catch (err) {
      setError(extractErrorMessage(err, 'Could not load AI tutor conversations.'));
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const openConversation = async (id) => {
    try {
      const response = await api.get(`/api/tutor/transcripts/${id}`);
      setOpen(response.data.conversation);
    } catch (err) {
      setError(extractErrorMessage(err, 'Could not open that conversation.'));
    }
  };

  const markReviewed = async (messageId) => {
    try {
      await api.post(`/api/tutor/flags/${messageId}/review`);
      load();
    } catch (err) {
      setError(extractErrorMessage(err, 'Could not mark that flag as checked.'));
    }
  };

  return (
    <section className="tutor-safety" aria-labelledby="tutor-safety-title">
      <h1 id="tutor-safety-title" className="page-title-sm">
        <ShieldAlert size={20} className="icon-inline" aria-hidden="true" /> {title}
      </h1>
      {error && <p role="alert" className="error-text">{error}</p>}

      <h2 className="section-title">Flags to check ({flags.length})</h2>
      {flags.length === 0 ? (
        <p className="muted">No messages need checking.</p>
      ) : (
        <ul className="rows">
          {flags.map((flag) => (
            <li key={flag.message_id} className="row row--stack">
              <p className="flag__head">
                <LevelBadge level={flag.level} />
                <strong>{flag.student?.full_name}</strong>
                <span className="muted small">
                  {flag.categories.map((c) => CATEGORY_LABELS[c] || c).join(', ')} · {formatDate(flag.created_at)}
                </span>
              </p>
              <p>&ldquo;{flag.content}&rdquo;</p>
              <div className="button-row">
                <Button variant="secondary" size="sm" onClick={() => openConversation(flag.conversation_id)}>Read conversation</Button>
                <Button variant="ghost" size="sm" onClick={() => markReviewed(flag.message_id)}>Mark as checked</Button>
              </div>
            </li>
          ))}
        </ul>
      )}

      <h2 className="section-title">Recent conversations</h2>
      {conversations.length === 0 ? (
        <p className="muted">No AI tutor conversations yet.</p>
      ) : (
        <ul className="rows">
          {conversations.slice(0, 30).map((c) => (
            <li key={c.id} className="row">
              <button type="button" className="link-button" onClick={() => openConversation(c.id)}>
                {c.student?.full_name}
              </button>
              <span className="muted small">
                {c.pupil_messages} message{c.pupil_messages === 1 ? '' : 's'} · {formatDate(c.updated_at)}
              </span>
              {c.flag_level !== 'none' && <LevelBadge level={c.flag_level} />}
            </li>
          ))}
        </ul>
      )}

      {open && (
        <div role="region" aria-label={`Conversation with ${open.student?.full_name}`} className="box conversation">
          <div className="conversation__head">
            <strong>{open.student?.full_name}</strong>
            <Button variant="ghost" size="sm" onClick={() => setOpen(null)}>Close</Button>
          </div>
          {open.messages.map((m) => (
            <p key={m.id} className="conversation__message">
              <strong>{m.role === 'user' ? 'Pupil' : 'Tutor'}:</strong> {m.content}{' '}
              {m.flag_level !== 'none' && <LevelBadge level={m.flag_level} />}
            </p>
          ))}
        </div>
      )}
    </section>
  );
};

export default TutorSafety;
