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

const levelStyle = (level) => ({
  fontSize: '0.8125rem',
  fontWeight: 'bold',
  padding: '2px 8px',
  borderRadius: '999px',
  background: level === 'red' ? 'var(--danger-bg)' : 'var(--warning-bg)',
  color: level === 'red' ? 'var(--danger)' : 'var(--warning)',
});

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
    <section className="card" style={{ padding: '16px', marginTop: '24px' }} aria-labelledby="tutor-safety-title">
      <h3 id="tutor-safety-title" style={{ marginTop: 0, display: 'flex', alignItems: 'center', gap: '8px' }}>
        <ShieldAlert size={18} aria-hidden="true" /> {title}
      </h3>
      {error && <p role="alert" style={{ color: 'var(--danger)' }}>{error}</p>}

      <h4 style={{ margin: '8px 0' }}>Flags to check ({flags.length})</h4>
      {flags.length === 0 ? (
        <p style={{ color: 'var(--text-muted)', fontSize: '0.9375rem' }}>No messages need checking.</p>
      ) : (
        <ul style={{ listStyle: 'none', padding: 0, margin: 0, display: 'flex', flexDirection: 'column', gap: '8px' }}>
          {flags.map((flag) => (
            <li key={flag.message_id} style={{ border: '1px solid var(--border)', borderRadius: '8px', padding: '10px' }}>
              <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '8px' }}>
                <span style={levelStyle(flag.level)}>{LEVEL_LABELS[flag.level]}</span>
                <strong>{flag.student?.full_name}</strong>
                <span style={{ fontSize: '0.875rem', color: 'var(--text-muted)' }}>
                  {flag.categories.map((c) => CATEGORY_LABELS[c] || c).join(', ')} · {formatDate(flag.created_at)}
                </span>
              </div>
              <p style={{ margin: '6px 0', fontSize: '0.9375rem' }}>&ldquo;{flag.content}&rdquo;</p>
              <div style={{ display: 'flex', gap: '8px' }}>
                <Button variant="secondary" size="sm" onClick={() => openConversation(flag.conversation_id)}>Read conversation</Button>
                <Button variant="ghost" size="sm" onClick={() => markReviewed(flag.message_id)}>Mark as checked</Button>
              </div>
            </li>
          ))}
        </ul>
      )}

      <h4 style={{ margin: '16px 0 8px' }}>Recent conversations</h4>
      {conversations.length === 0 ? (
        <p style={{ color: 'var(--text-muted)', fontSize: '0.9375rem' }}>No AI tutor conversations yet.</p>
      ) : (
        <ul style={{ listStyle: 'none', padding: 0, margin: 0 }}>
          {conversations.slice(0, 30).map((c) => (
            <li key={c.id} style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '8px', padding: '6px 0', borderTop: '1px solid var(--surface-sunken)' }}>
              <button type="button" onClick={() => openConversation(c.id)} style={{ background: 'none', border: 'none', color: 'var(--primary)', textDecoration: 'underline', cursor: 'pointer', padding: 0, fontSize: '0.9375rem' }}>
                {c.student?.full_name}
              </button>
              <span style={{ fontSize: '0.875rem', color: 'var(--text-muted)' }}>
                {c.pupil_messages} message{c.pupil_messages === 1 ? '' : 's'} · {formatDate(c.updated_at)}
              </span>
              {c.flag_level !== 'none' && <span style={levelStyle(c.flag_level)}>{LEVEL_LABELS[c.flag_level]}</span>}
            </li>
          ))}
        </ul>
      )}

      {open && (
        <div role="region" aria-label={`Conversation with ${open.student?.full_name}`} style={{ marginTop: '16px', border: '1px solid var(--border)', borderRadius: '8px', padding: '12px', background: 'var(--surface-muted)' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <strong>{open.student?.full_name}</strong>
            <Button variant="ghost" size="sm" onClick={() => setOpen(null)}>Close</Button>
          </div>
          {open.messages.map((m) => (
            <p key={m.id} style={{ margin: '8px 0', fontSize: '0.9375rem' }}>
              <strong>{m.role === 'user' ? 'Pupil' : 'Tutor'}:</strong> {m.content}{' '}
              {m.flag_level !== 'none' && <span style={levelStyle(m.flag_level)}>{LEVEL_LABELS[m.flag_level]}</span>}
            </p>
          ))}
        </div>
      )}
    </section>
  );
};

export default TutorSafety;
