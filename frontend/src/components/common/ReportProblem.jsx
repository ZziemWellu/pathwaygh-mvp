import React, { useState } from 'react';
import { FlagIcon } from 'lucide-react';
import api, { extractErrorMessage } from '../../services/api';
import Button from '../ui/Button';

export const REPORT_REASONS = [
  ['wrong_answer', 'The answer is wrong'],
  ['unclear', "It's hard to understand"],
  ['spelling_or_grammar', 'Spelling or grammar mistake'],
  ['not_for_my_level', "It's not for my class"],
  ['inappropriate', 'Something unkind or unsuitable'],
  ['other', 'Something else'],
];

// "Report a problem" on a practice question or a lesson. Reports go to the
// admins' queue (Content tools > Reports); the reporter isn't shown there.
// note: prefixed to the details, e.g. which assignment question it was.
const ReportProblem = ({ itemType, itemId, note }) => {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState('wrong_answer');
  const [details, setDetails] = useState('');
  const [state, setState] = useState('idle');
  const [error, setError] = useState(null);
  const formId = `report-${itemType}-${itemId}`;

  const submit = async (e) => {
    e.preventDefault();
    setState('sending');
    setError(null);
    try {
      await api.post('/api/content/reports', { item_type: itemType, item_id: itemId, reason, details: [note, details.trim()].filter(Boolean).join(' ') || null });
      setState('sent');
    } catch (err) {
      setError(extractErrorMessage(err, "We couldn't send that. Please try again."));
      setState('idle');
    }
  };

  if (state === 'sent') {
    return <p role="status" className="subtle small" style={{ marginTop: '12px' }}>Thank you. We&apos;ll check it.</p>;
  }

  if (!open) {
    return (
      <button type="button" className="link-button small subtle-link" onClick={() => setOpen(true)}>
        <FlagIcon size={14} className="icon-inline" aria-hidden="true" /> Report a problem
      </button>
    );
  }

  return (
    <form onSubmit={submit} aria-label="Report a problem" className="frame" style={{ marginTop: '12px' }}>
      <div className="field">
        <label htmlFor={`${formId}-reason`} className="field__label">What&apos;s wrong?</label>
        <select id={`${formId}-reason`} className="form-select" value={reason} onChange={(e) => setReason(e.target.value)}>
          {REPORT_REASONS.map(([value, label]) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </select>
      </div>
      <div className="field">
        <label htmlFor={`${formId}-details`} className="field__label">Tell us more (optional)</label>
        <textarea id={`${formId}-details`} className="form-textarea" value={details} maxLength={1000} onChange={(e) => setDetails(e.target.value)} />
      </div>
      {error && <p role="alert" className="error-text small">{error}</p>}
      <div className="button-row">
        <Button type="submit" size="sm" disabled={state === 'sending'}>{state === 'sending' ? 'Sending…' : 'Send report'}</Button>
        <Button variant="secondary" size="sm" onClick={() => setOpen(false)}>Cancel</Button>
      </div>
    </form>
  );
};

export default ReportProblem;
