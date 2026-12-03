import React, { useEffect, useState } from 'react';
import { Copy, Download } from 'lucide-react';
import api, { extractErrorMessage } from '../../services/api';
import { formatDate } from '../../utils/date';
import Button from '../../components/ui/Button';
import StudentLogins from './StudentLogins';
import StudentRowActions from './StudentRowActions';
import AiConsentToggle from './AiConsentToggle';
import TutorSafety from './TutorSafety';
import ClassProgress from './ClassProgress';
import LicenceCard from './LicenceCard';
import './SchoolAdmin.css';

export const VIEWS = [
  ['pupils', 'Pupils and logins'],
  ['progress', 'Class progress'],
  ['safety', 'AI tutor safety'],
  ['licence', 'Licence'],
];

// Which view to open: ?view=…, or the licence when coming back from
// checkout (?payment_reference=…), else class progress.
const initialView = () => {
  const params = new URLSearchParams(window.location.search);
  const asked = params.get('view');
  if (VIEWS.some(([key]) => key === asked)) return asked;
  if (params.get('payment_reference') || params.get('reference') || params.get('trxref')) return 'licence';
  return 'progress';
};

const SchoolNav = ({ view, onChange }) => (
  <nav aria-label="School" className="school-nav">
    {VIEWS.map(([key, label]) => (
      <button
        key={key}
        type="button"
        className="school-nav__item"
        aria-current={view === key ? 'page' : undefined}
        onClick={() => onChange(key)}
      >
        {label}
      </button>
    ))}
  </nav>
);

const SchoolAdminDashboard = () => {
  const [view, setView] = useState(initialView);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [copied, setCopied] = useState(false);
  const [attesting, setAttesting] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState(null);
  const [bulkConsentBusy, setBulkConsentBusy] = useState(false);
  const [bulkConsentError, setBulkConsentError] = useState(null);

  useEffect(() => {
    fetchDashboard();
  }, []);

  const changeView = (next) => {
    setView(next);
    const url = new URL(window.location.href);
    url.searchParams.set('view', next);
    window.history.replaceState(window.history.state, '', `${url.pathname}${url.search}`);
  };

  const consentForAll = async () => {
    setBulkConsentBusy(true);
    setBulkConsentError(null);
    try {
      await api.post('/api/school/students/ai-consent', { consent: true, all_students: true });
      await fetchDashboard({ quiet: true });
    } catch (err) {
      setBulkConsentError(extractErrorMessage(err, 'Could not record consent.'));
    } finally {
      setBulkConsentBusy(false);
    }
  };

  const handleExport = async () => {
    setExporting(true);
    setExportError(null);
    try {
      const response = await api.get('/api/school/dashboard/export.csv', { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([response.data], { type: 'text/csv' }));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `${data?.school?.join_code || 'school'}-progress-${new Date().toISOString().slice(0, 10)}.csv`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setExportError('Could not download the report. Please try again.');
    } finally {
      setExporting(false);
    }
  };

  const fetchDashboard = async ({ quiet = false } = {}) => {
    if (!quiet) setLoading(true);
    setError(null);
    try {
      const response = await api.get('/api/school/dashboard');
      setData(response.data);
    } catch (err) {
      setError(err.response?.status === 403 ? 'School admin access required.' : 'Failed to load school dashboard.');
    } finally {
      setLoading(false);
    }
  };

  const copyJoinCode = () => {
    if (!data?.school?.join_code) return;
    navigator.clipboard?.writeText(data.school.join_code);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const toggleConsent = async (checked) => {
    setAttesting(true);
    try {
      const response = await api.patch('/api/school/consent', { attested: checked });
      setData((prev) => ({ ...prev, school: response.data.school }));
    } catch (err) {
      // no-op - checkbox will simply not reflect the change, safe failure mode
    } finally {
      setAttesting(false);
    }
  };

  if (loading) return <div className="loading" role="status">Loading…</div>;
  if (error) return <div className="page"><p role="alert" className="error-text">{error}</p></div>;
  if (!data) return null;

  const { school, roster, summary, licence } = data;
  // Per-student stats are part of the licence; the backend omits them on
  // the free plan, so the columns go too.
  const detailed = Boolean(licence?.premium);

  return (
    <div className="page page--wide">
      <p className="muted small">{school?.name || 'Your school'}</p>
      <SchoolNav view={view} onChange={changeView} />

      {view === 'progress' && <ClassProgress />}
      {view === 'safety' && <TutorSafety />}
      {view === 'licence' && <LicenceCard onLicenceChange={() => fetchDashboard({ quiet: true })} />}

      {view === 'pupils' && (
        <>
          <div className="school-head">
            <div>
              <h1>Pupils and logins</h1>
              <p className="muted">
                {summary.student_count} pupils · average completion {summary.average_completion_rate}% · average quiz score {summary.average_quiz_score}%
              </p>
            </div>
            <Button variant="secondary" icon={Copy} onClick={copyJoinCode} aria-label={`Copy join code ${school?.join_code || ''}`}>
              Join code <span className="join-code strong">{school?.join_code}</span>
            </Button>
          </div>
          {copied && <p className="text-action small" role="status">Join code copied.</p>}

          <section className="school-section" aria-label="Parental consent">
            <label className="check">
              <input
                type="checkbox"
                checked={school?.parent_consent_attested || false}
                disabled={attesting}
                onChange={(e) => toggleConsent(e.target.checked)}
              />
              <span>
                Our school has obtained parental or guardian consent for enrolled students under 18 to use this platform, as part of our standard enrollment process.
              </span>
            </label>
            {school?.parent_consent_attested && school?.parent_consent_attested_at && (
              <p className="muted small">Confirmed {formatDate(school.parent_consent_attested_at)}</p>
            )}
          </section>

          <StudentLogins consentConfirmed={!!school?.parent_consent_attested} onIssued={() => fetchDashboard({ quiet: true })} />

          {roster.length === 0 ? (
            <p className="note">No pupils yet. Share the join code so pupils can link themselves to {school?.name}.</p>
          ) : (
            <section className="school-section" aria-labelledby="roster-title">
              <div className="school-roster__bar">
                <h2 id="roster-title" className="section-title">Pupils</h2>
                {detailed ? (
                  <Button variant="secondary" size="sm" icon={Download} onClick={handleExport} disabled={exporting}>
                    {exporting ? 'Preparing…' : 'Download spreadsheet'}
                  </Button>
                ) : (
                  <span className="school-roster__note">Progress for each pupil comes with the school licence.</span>
                )}
              </div>
              {exportError && <p className="licence-card__error" role="alert">{exportError}</p>}
              <p className="muted small">
                The AI tutor stays off for each pupil until you record that their parent or guardian agrees.
              </p>
              <Button variant="secondary" size="sm" onClick={consentForAll} disabled={bulkConsentBusy}>
                {bulkConsentBusy ? 'Saving…' : 'Parents agree for all pupils'}
              </Button>
              {bulkConsentError && <p className="licence-card__error" role="alert">{bulkConsentError}</p>}
              <div className="table-wrap" style={{ marginTop: '12px' }}>
                <table className="table">
                  <thead>
                    <tr>
                      <th scope="col">Name</th>
                      <th scope="col">Email or username</th>
                      <th scope="col">Class</th>
                      <th scope="col">Level and login</th>
                      <th scope="col">AI tutor</th>
                      {detailed && (
                        <>
                          <th scope="col" className="num">Courses</th>
                          <th scope="col" className="num">Lessons</th>
                          <th scope="col" className="num">Quizzes</th>
                          <th scope="col" className="num">Avg. Score</th>
                        </>
                      )}
                    </tr>
                  </thead>
                  <tbody>
                    {roster.map((student) => (
                      <tr key={student.id}>
                        <td>
                          {student.full_name}
                          {student.is_school_admin && <span className="badge" style={{ marginLeft: '6px' }}>Admin</span>}
                        </td>
                        <td>{student.email || student.username}</td>
                        <td>{student.grade || '–'}</td>
                        <td>
                          {!student.is_school_admin && <StudentRowActions key={student.level} student={student} onChanged={() => fetchDashboard({ quiet: true })} />}
                        </td>
                        <td>
                          {!student.is_school_admin && <AiConsentToggle student={student} onChanged={() => fetchDashboard({ quiet: true })} />}
                        </td>
                        {detailed && (
                          <>
                            <td className="num">{student.courses_enrolled}</td>
                            <td className="num">{student.lessons_completed}/{student.lessons_total}</td>
                            <td className="num">{student.quizzes_taken}</td>
                            <td className="num">{student.quizzes_taken > 0 ? `${student.average_quiz_score}%` : '–'}</td>
                          </>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </>
      )}
    </div>
  );
};

export default SchoolAdminDashboard;
