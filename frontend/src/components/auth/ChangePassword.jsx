import React, { useState } from 'react';
import api, { extractErrorMessage } from '../../services/api';
import Button from '../ui/Button';

// Shown instead of the app until a school-issued temporary password is replaced.
const ChangePassword = ({ user, onChanged, onLogout }) => {
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [confirm, setConfirm] = useState('');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    if (next.length < 8) {
      setError('Your new password needs at least 8 characters.');
      return;
    }
    if (next !== confirm) {
      setError('The two new passwords are different.');
      return;
    }
    setSaving(true);
    setError('');
    try {
      const response = await api.post('/api/auth/change-password', { current_password: current, new_password: next });
      onChanged(response.data.user, response.data.token);
    } catch (err) {
      setError(extractErrorMessage(err, 'Could not change your password. Please try again.'));
    } finally {
      setSaving(false);
    }
  };

  const field = { width: '100%', padding: '10px', border: '1px solid var(--line)', borderRadius: '8px', fontSize: '0.9375rem' };
  const label = { display: 'block', marginBottom: '4px', fontWeight: 'bold' };
  const row = { marginBottom: '16px' };

  return (
    <main className="auth page">
      <h1 className="auth__title">Choose your own password</h1>
      <p>
        Welcome, {user?.full_name}. Your school gave you a password to start with.
        Please choose a new one that only you know. Ask a parent or teacher if you need help.
      </p>
      {error && <p role="alert" className="error-text">{error}</p>}
      <form onSubmit={submit}>
        <div className="field">
          <label htmlFor="current-password" className="field__label">Password from your school</label>
          <input id="current-password" type="password" autoComplete="current-password" required value={current} onChange={(e) => setCurrent(e.target.value)} className="form-input" />
        </div>
        <div className="field">
          <label htmlFor="new-password" className="field__label">New password</label>
          <input id="new-password" type="password" autoComplete="new-password" required value={next} onChange={(e) => setNext(e.target.value)} className="form-input" />
        </div>
        <div className="field">
          <label htmlFor="confirm-new-password" className="field__label">New password again</label>
          <input id="confirm-new-password" type="password" autoComplete="new-password" required value={confirm} onChange={(e) => setConfirm(e.target.value)} className="form-input" />
        </div>
        <Button type="submit" disabled={saving} block>{saving ? 'Saving…' : 'Save my password'}</Button>
      </form>
      <p className="auth__foot">
        <button type="button" onClick={onLogout} className="link-button">Sign out</button>
      </p>
    </main>
  );
};

export default ChangePassword;
