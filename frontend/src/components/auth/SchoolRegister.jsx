import React, { useState } from 'react';
import api, { extractErrorMessage } from '../../services/api';
import { getCountry } from '../../constants/auth';
import Button from '../ui/Button';

const ROLES = [
  ['headteacher', 'Head teacher'],
  ['assistant_headteacher', 'Assistant head teacher'],
  ['teacher', 'Teacher'],
  ['ict_coordinator', 'ICT coordinator'],
  ['administrator', 'School administrator'],
  ['other', 'Other'],
];


// Sign-up for the adult who runs a school's account. Unlike the student form,
// there's no class, level or parent consent: it creates the school and makes
// this person its admin, with the first term free.
const SchoolRegister = ({ onSuccess, onShowPrivacy }) => {
  const [form, setForm] = useState({
    school_name: '',
    full_name: '',
    role: '',
    email: '',
    phone: '',
    password: '',
    confirm_password: '',
    authorised: false,
  });
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  const change = (e) => {
    const { name, type, checked, value } = e.target;
    setForm((current) => ({ ...current, [name]: type === 'checkbox' ? checked : value }));
  };

  const submit = async (e) => {
    e.preventDefault();
    if (form.password.length < 8) {
      setError('Your password needs at least 8 characters.');
      return;
    }
    if (form.password !== form.confirm_password) {
      setError('The two passwords are different.');
      return;
    }
    if (!form.authorised) {
      setError("Please confirm you're authorised to register this school.");
      return;
    }
    setSaving(true);
    setError('');
    try {
      const response = await api.post('/api/school/register', {
        school_name: form.school_name.trim(),
        full_name: form.full_name.trim(),
        role: form.role,
        email: form.email.trim(),
        phone: form.phone.trim(),
        password: form.password,
        country: getCountry(),
        authorised: form.authorised,
      });
      onSuccess(response.data.user, response.data.token);
    } catch (err) {
      setError(!err.response ? 'The server may be starting up. Please wait a moment and try again.' : extractErrorMessage(err, 'Could not create the school account.'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="auth">
      <h1 className="auth__title">Create a school account</h1>
      <p className="muted">
        For head teachers and school staff. Your first term is free.
      </p>
      {error && <p role="alert" className="error-text">{error}</p>}
      <form onSubmit={submit}>
        <div className="field">
          <label htmlFor="school_name" className="field__label">School name</label>
          <input id="school_name" name="school_name" required maxLength={255} value={form.school_name} onChange={change} className="form-input" placeholder="For example, Accra Academy" />
        </div>
        <div className="field">
          <label htmlFor="school_full_name" className="field__label">Your full name</label>
          <input id="school_full_name" name="full_name" required maxLength={255} autoComplete="name" value={form.full_name} onChange={change} className="form-input" />
        </div>
        <div className="field">
          <label htmlFor="school_role" className="field__label">Your role at the school</label>
          <select id="school_role" name="role" required value={form.role} onChange={change} className="form-select">
            <option value="">Choose your role</option>
            {ROLES.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="school_email" className="field__label">Work email</label>
          <input id="school_email" name="email" type="email" required autoComplete="email" value={form.email} onChange={change} className="form-input" />
          <p className="field__help">You sign in with this, and payment receipts go here.</p>
        </div>
        <div className="field">
          <label htmlFor="school_phone" className="field__label">Phone number</label>
          <input id="school_phone" name="phone" type="tel" required autoComplete="tel" value={form.phone} onChange={change} className="form-input" placeholder="024 123 4567" />
        </div>
        <div className="field">
          <label htmlFor="school_password" className="field__label">Password</label>
          <input id="school_password" name="password" type="password" required minLength={8} autoComplete="new-password" value={form.password} onChange={change} className="form-input" />
        </div>
        <div className="field">
          <label htmlFor="school_confirm_password" className="field__label">Confirm password</label>
          <input id="school_confirm_password" name="confirm_password" type="password" required autoComplete="new-password" value={form.confirm_password} onChange={change} className="form-input" />
        </div>
        <div className="field">
          <label className="check">
            <input type="checkbox" name="authorised" checked={form.authorised} onChange={change} />
            <span>
              I&apos;m 18 or older and authorised to register this school. I agree to the{' '}
              <a href="/terms">Terms</a> and the{' '}
              <button type="button" onClick={onShowPrivacy} className="link-button">Privacy policy</button>.
            </span>
          </label>
        </div>
        <Button type="submit" disabled={saving} block>
          {saving ? 'Creating your school…' : 'Create school account'}
        </Button>
      </form>
    </div>
  );
};

export default SchoolRegister;
