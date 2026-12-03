import React, { useState } from 'react';
import api, { extractErrorMessage } from '../../services/api';

// Records whether this pupil's parent or guardian agrees to them using the AI
// tutor. Until it's ticked, the tutor stays off for the pupil (everything
// else keeps working).
const AiConsentToggle = ({ student, onChanged }) => {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const toggle = async (consent) => {
    setBusy(true);
    setError('');
    try {
      await api.patch(`/api/school/students/${student.id}/ai-consent`, { consent });
      onChanged?.();
    } catch (err) {
      setError(extractErrorMessage(err, 'Could not save.'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
      <label style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', fontSize: '0.875rem' }}>
        <input
          type="checkbox"
          checked={!!student.ai_consent}
          disabled={busy}
          onChange={(e) => toggle(e.target.checked)}
          aria-label={`Parent agrees to AI tutor for ${student.full_name}`}
        />
        Parent agrees
      </label>
      {error && <span role="alert" style={{ fontSize: '0.875rem', color: 'var(--not-passed)' }}>{error}</span>}
    </div>
  );
};

export default AiConsentToggle;
