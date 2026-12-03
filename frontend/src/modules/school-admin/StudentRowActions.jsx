import React, { useState } from 'react';
import api, { extractErrorMessage } from '../../services/api';

const LEVELS = [['primary', 'Primary'], ['jhs', 'JHS'], ['shs', 'SHS']];

// Correcting a level needs a reason, which is kept with the change. Resetting a
// password is only offered for school-issued logins.
const StudentRowActions = ({ student, onChanged }) => {
  const [level, setLevel] = useState(student.level || '');
  const [reason, setReason] = useState('');
  const [temporary, setTemporary] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const changing = level && level !== (student.level || '');

  const saveLevel = async () => {
    setBusy(true);
    setError('');
    try {
      await api.patch(`/api/school/students/${student.id}/level`, { level, reason });
      setReason('');
      onChanged?.();
    } catch (err) {
      setError(extractErrorMessage(err, 'Could not change the level.'));
    } finally {
      setBusy(false);
    }
  };

  const resetPassword = async () => {
    setBusy(true);
    setError('');
    try {
      const response = await api.post(`/api/school/students/${student.id}/reset-password`);
      setTemporary(response.data.temporary_password);
    } catch (err) {
      setError(extractErrorMessage(err, 'Could not reset the password.'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="cell-stack">
      <select aria-label={`Level for ${student.full_name}`} value={level} onChange={(e) => setLevel(e.target.value)} className="form-select form-select--sm">
        {!student.level && <option value="">Not set</option>}
        {LEVELS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select>
      {changing && (
        <>
          <input aria-label={`Reason for changing ${student.full_name}'s level`} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Reason for the change" maxLength={255} className="form-input form-input--sm" />
          <button type="button" disabled={busy || reason.trim().length < 3} onClick={saveLevel} className="btn btn-secondary btn-sm">Save level</button>
        </>
      )}
      {!student.email && (
        <button type="button" disabled={busy} onClick={resetPassword} className="btn btn-ghost btn-sm">Reset password</button>
      )}
      {temporary && <span className="small">New password: <code>{temporary}</code></span>}
      {error && <span role="alert" className="error-text small">{error}</span>}
    </div>
  );
};

export default StudentRowActions;
