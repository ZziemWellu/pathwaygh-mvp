import React, { useEffect, useState } from 'react';
import { Building2, Copy, Download } from 'lucide-react';
import api, { extractErrorMessage } from '../../services/api';
import { formatDate } from '../../utils/date';
import PageHeader from '../../components/ui/PageHeader';
import Button from '../../components/ui/Button';
import StudentLogins from './StudentLogins';
import StudentRowActions from './StudentRowActions';
import AiConsentToggle from './AiConsentToggle';
import TutorSafety from './TutorSafety';
import ClassProgress from './ClassProgress';
import LicenceCard from './LicenceCard';
import './SchoolAdmin.css';

const SchoolAdminDashboard = () => {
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

  // ?view=progress (from Home's "pupils are stuck" row and the School tab),
  // ?view=safety or ?view=licence: open the page at that section.
  const loaded = Boolean(data);
  useEffect(() => {
    if (!loaded) return;
    const view = new URLSearchParams(window.location.search).get('view');
    const target = view && document.getElementById(`school-${view}`);
    target?.scrollIntoView?.({ block: 'start' });
  }, [loaded]);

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
    navigator.clipboard.writeText(data.school.join_code);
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

  if (loading) return <div style={{ textAlign: 'center', padding: '40px' }}>Loading...</div>;
  if (error) return <div style={{ textAlign: 'center', padding: '40px', color: 'var(--danger)' }}>{error}</div>;
  if (!data) return null;

  const { school, roster, summary, licence } = data;
  // Per-student stats are part of the licence; the backend omits them on
  // the free plan, so the columns go too.
  const detailed = Boolean(licence?.premium);

  return (
    <div style={{ maxWidth: '1000px', margin: '0 auto', padding: '20px' }}>
      <PageHeader
        icon={Building2}
        title={`${school?.name || 'School'} Dashboard`}
        actions={
          <button
            type="button"
            style={{ display: 'inline-flex', alignItems: 'center', gap: '8px', padding: '8px 14px', background: 'var(--primary-bg)', color: 'var(--text)', border: '1px solid var(--primary-border)', borderRadius: '8px', fontSize: '0.9375rem', cursor: 'pointer' }}
            onClick={copyJoinCode}
            title="Click to copy"
            aria-label={`Copy join code ${school?.join_code || ''}`}
          >
            Join code: <strong>{school?.join_code}</strong>
            <Copy size={14} aria-hidden="true" />
            {copied && <span style={{ color: 'var(--primary)' }} role="status">Copied!</span>}
          </button>
        }
      />

      <div className="card" style={{ padding: '16px', marginBottom: '24px' }}>
        <label style={{ display: 'flex', alignItems: 'flex-start', gap: '10px', cursor: 'pointer' }}>
          <input
            type="checkbox"
            checked={school?.parent_consent_attested || false}
            disabled={attesting}
            onChange={(e) => toggleConsent(e.target.checked)}
            style={{ marginTop: '3px' }}
          />
          <span style={{ fontSize: '0.9375rem' }}>
            Our school has obtained parental or guardian consent for enrolled students under 18 to use this platform, as part of our standard enrollment process.
          </span>
        </label>
        {school?.parent_consent_attested && school?.parent_consent_attested_at && (
          <p style={{ fontSize: '0.875rem', color: 'var(--text-muted)', marginTop: '8px', marginLeft: '26px' }}>
            Confirmed {formatDate(school.parent_consent_attested_at)}
          </p>
        )}
      </div>

      <div id="school-licence">
        <LicenceCard onLicenceChange={() => fetchDashboard({ quiet: true })} />
      </div>
      <StudentLogins consentConfirmed={!!school?.parent_consent_attested} onIssued={() => fetchDashboard({ quiet: true })} />

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: '16px', marginBottom: '24px' }}>
        <div className="card" style={{ padding: '16px', textAlign: 'center' }}>
          <div style={{ fontSize: '1.75rem', fontWeight: 'bold', color: 'var(--primary)' }}>{summary.student_count}</div>
          <div style={{ fontSize: '0.875rem', color: 'var(--gray-500)' }}>Students</div>
        </div>
        <div className="card" style={{ padding: '16px', textAlign: 'center' }}>
          <div style={{ fontSize: '1.75rem', fontWeight: 'bold', color: 'var(--primary)' }}>{summary.average_completion_rate}%</div>
          <div style={{ fontSize: '0.875rem', color: 'var(--gray-500)' }}>Avg. Completion</div>
        </div>
        <div className="card" style={{ padding: '16px', textAlign: 'center' }}>
          <div style={{ fontSize: '1.75rem', fontWeight: 'bold', color: 'var(--primary)' }}>{summary.average_quiz_score}%</div>
          <div style={{ fontSize: '0.875rem', color: 'var(--gray-500)' }}>Avg. Quiz Score</div>
        </div>
      </div>

      {roster.length === 0 ? (
        <div className="card" style={{ textAlign: 'center', padding: '40px', color: 'var(--gray-500)' }}>
          No students yet. Share the join code above so students can link themselves to {school?.name}.
        </div>
      ) : (
        <>
          <div className="school-roster__bar">
            <h3>Students</h3>
            {detailed ? (
              <Button variant="secondary" size="sm" icon={Download} onClick={handleExport} disabled={exporting}>
                {exporting ? 'Preparing…' : 'Download spreadsheet'}
              </Button>
            ) : (
              <span className="school-roster__note">Progress for each student comes with the school licence.</span>
            )}
          </div>
          {exportError && <p className="licence-card__error" role="alert">{exportError}</p>}
          <p style={{ fontSize: '0.9375rem', color: 'var(--text-muted)', margin: '0 0 8px' }}>
            The AI tutor stays off for each pupil until you record that their parent or guardian agrees.{' '}
            <Button variant="secondary" size="sm" onClick={consentForAll} disabled={bulkConsentBusy}>
              {bulkConsentBusy ? 'Saving…' : 'Parents agree for all pupils'}
            </Button>
          </p>
          {bulkConsentError && <p className="licence-card__error" role="alert">{bulkConsentError}</p>}
        <div style={{ overflowX: 'auto' }}>
          <table className="card card--flush" style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead>
              <tr style={{ background: 'var(--surface-muted)', textAlign: 'left' }}>
                <th style={cellStyle}>Name</th>
                <th style={cellStyle}>Email</th>
                <th style={cellStyle}>Grade</th>
                <th style={cellStyle}>Level and login</th>
                <th style={cellStyle}>AI tutor</th>
                {detailed && (
                  <>
                    <th style={cellStyle}>Courses</th>
                    <th style={cellStyle}>Lessons</th>
                    <th style={cellStyle}>Quizzes</th>
                    <th style={cellStyle}>Avg. Score</th>
                  </>
                )}
              </tr>
            </thead>
            <tbody>
              {roster.map((student) => (
                <tr key={student.id} style={{ borderTop: '1px solid var(--surface-sunken)' }}>
                  <td style={cellStyle}>
                    {student.full_name}
                    {student.is_school_admin && (
                      <span style={{ marginLeft: '6px', fontSize: '0.8125rem', fontWeight: 'bold', color: 'var(--primary)', background: 'var(--primary-bg)', padding: '2px 8px', borderRadius: '999px' }}>
                        Admin
                      </span>
                    )}
                  </td>
                  <td style={cellStyle}>{student.email || student.username}</td>
                  <td style={cellStyle}>{student.grade || '-'}</td>
                  <td style={cellStyle}>
                    {!student.is_school_admin && <StudentRowActions key={student.level} student={student} onChanged={() => fetchDashboard({ quiet: true })} />}
                  </td>
                  <td style={cellStyle}>
                    {!student.is_school_admin && <AiConsentToggle student={student} onChanged={() => fetchDashboard({ quiet: true })} />}
                  </td>
                  {detailed && (
                    <>
                      <td style={cellStyle}>{student.courses_enrolled}</td>
                      <td style={cellStyle}>{student.lessons_completed}/{student.lessons_total}</td>
                      <td style={cellStyle}>{student.quizzes_taken}</td>
                      <td style={cellStyle}>{student.quizzes_taken > 0 ? `${student.average_quiz_score}%` : '-'}</td>
                    </>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        </>
      )}

      {roster.length > 0 && (
        <div id="school-progress">
          <ClassProgress />
        </div>
      )}

      <div id="school-safety">
        <TutorSafety />
      </div>
    </div>
  );
};

const cellStyle = { padding: '10px 14px', fontSize: '0.9375rem' };

export default SchoolAdminDashboard;
