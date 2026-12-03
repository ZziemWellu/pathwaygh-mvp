import React, { useState } from 'react';
import { KeyRound, Printer } from 'lucide-react';
import api, { extractErrorMessage } from '../../services/api';
import Button from '../../components/ui/Button';

// "Ama Mensah, Primary 4, 024 123 4567": the phone is optional.
export const parseStudentLines = (text) =>
  text
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => {
      const [fullName = '', grade = '', phone = ''] = line.split(',').map((part) => part.trim());
      return { full_name: fullName, grade, guardian_phone: phone || null };
    });

// Issues usernames and one-time passwords for pupils with no email. The
// passwords are only ever on screen here, so the admin prints them straight away.
const StudentLogins = ({ onIssued, consentConfirmed }) => {
  const [text, setText] = useState('');
  const [issued, setIssued] = useState([]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const submit = async (e) => {
    e.preventDefault();
    const students = parseStudentLines(text);
    if (!students.length) return;
    setSaving(true);
    setError('');
    try {
      const response = await api.post('/api/school/students', { students });
      setIssued(response.data.students);
      setText('');
      onIssued?.();
    } catch (err) {
      setError(extractErrorMessage(err, 'Could not create those logins.'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="school-section" aria-labelledby="student-logins-title">
      <h2 id="student-logins-title" className="section-title">
        <KeyRound size={18} className="icon-inline" aria-hidden="true" /> Create logins for pupils with no email
      </h2>
      <p className="muted">
        Add one pupil per line: name, class, and a parent&apos;s phone if you have it. Up to 50 at a time.
        Pupils choose their own password the first time they sign in.
      </p>
      {!consentConfirmed && (
        <p className="text-not-passed small">
          First tick the box above to confirm your school has collected parents&apos; consent.
        </p>
      )}
      <form onSubmit={submit}>
        <label htmlFor="student-lines" className="field__label">Pupils</label>
        <textarea
          id="student-lines"
          rows={5}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={'Ama Mensah, Primary 4, 024 123 4567\nKofi Boateng, Primary 5'}
          className="form-textarea"
        />
        <Button type="submit" className="stack-on-phone" disabled={saving || !text.trim() || !consentConfirmed}>
          {saving ? 'Creating…' : 'Create logins'}
        </Button>
      </form>
      {error && <p role="alert" className="error-text">{error}</p>}
      {issued.length > 0 && (
        <div className="issued">
          <p className="strong">Print these now. You won&apos;t be able to see these passwords again.</p>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr><th scope="col">Name</th><th scope="col">Class</th><th scope="col">Username</th><th scope="col">Password</th></tr>
              </thead>
              <tbody>
                {issued.map((s) => (
                  <tr key={s.username}>
                    <td>{s.full_name}</td><td>{s.grade}</td><td><code>{s.username}</code></td><td><code>{s.temporary_password}</code></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Button variant="secondary" icon={Printer} onClick={() => window.print()}>
            Print
          </Button>
        </div>
      )}
    </section>
  );
};

export default StudentLogins;
