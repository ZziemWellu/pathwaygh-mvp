import React, { useCallback, useEffect, useState } from 'react';
import api, { extractErrorMessage } from '../../services/api';
import { formatDate } from '../../utils/date';
import Button from '../../components/ui/Button';
import { lessonStatusLabel, statusBadgeStyle } from '../learn/lessonStatus';

// Lesson assignments, for school staff: each pupil's furthest lesson, best
// scores, who is stuck (3 failed tries on a lesson), and unlocking the next
// lesson with a reason. The server keeps who unlocked what, when and why.

const UnlockForm = ({ pupil, course, onDone }) => {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.post(`/api/school/students/${pupil.id}/unlock`, { lesson_id: course.next_locked.id, reason: reason.trim() });
      setOpen(false);
      setReason('');
      onDone();
    } catch (err) {
      setError(extractErrorMessage(err, 'Could not unlock the lesson.'));
    } finally {
      setBusy(false);
    }
  };

  if (!open) {
    return (
      <Button size="sm" variant="secondary" onClick={() => setOpen(true)}>
        Unlock next lesson
      </Button>
    );
  }
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', minWidth: '180px' }}>
      <span style={{ fontSize: '0.875rem' }}>Unlock “{course.next_locked.title}” for {pupil.full_name}</span>
      <input
        aria-label={`Reason for unlocking ${course.next_locked.title} for ${pupil.full_name}`}
        placeholder="Reason (required)"
        value={reason}
        maxLength={255}
        onChange={(e) => setReason(e.target.value)}
        style={{ padding: '6px', fontSize: '0.875rem' }}
      />
      <div style={{ display: 'flex', gap: '6px' }}>
        <Button size="sm" onClick={save} disabled={busy || reason.trim().length < 3}>
          {busy ? 'Saving…' : 'Unlock'}
        </Button>
        <Button size="sm" variant="ghost" onClick={() => setOpen(false)}>
          Cancel
        </Button>
      </div>
      {error && <span role="alert" style={{ fontSize: '0.875rem', color: 'var(--danger)' }}>{error}</span>}
    </div>
  );
};

const History = ({ pupil }) => {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => {
    api
      .get(`/api/school/students/${pupil.id}/assignment-history`)
      .then((r) => setData(r.data))
      .catch((err) => setError(extractErrorMessage(err, 'Could not load the history.')));
  }, [pupil.id]);
  if (error) return <p role="alert" style={{ color: 'var(--danger)', fontSize: '0.875rem' }}>{error}</p>;
  if (!data) return <p style={{ fontSize: '0.875rem' }}>Loading...</p>;
  return (
    <div style={{ fontSize: '0.875rem' }}>
      {(data.unlocks || []).length > 0 && (
        <>
          <strong>Unlocks</strong>
          <ul style={{ margin: '4px 0 8px', paddingLeft: '18px' }}>
            {data.unlocks.map((u) => (
              <li key={u.id}>
                {u.lesson.title}: unlocked by {u.by || 'a staff member'} on {formatDate(u.at)}. Reason: {u.reason}
              </li>
            ))}
          </ul>
        </>
      )}
      <strong>Assignment tries</strong>
      {!data.attempts?.length ? (
        <p style={{ margin: '4px 0' }}>None yet.</p>
      ) : (
        <ul style={{ margin: '4px 0', paddingLeft: '18px' }}>
          {data.attempts.map((a, i) => (
            <li key={i}>
              {a.lesson.title}: {a.score}% ({a.passed ? 'passed' : 'not passed'}{a.test_out ? ', tested out' : ''}) on {formatDate(a.submitted_at)}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
};

// Loaded only when opened, so the class view doesn't fetch every pupil's history.
const HistoryToggle = ({ pupil }) => {
  const [open, setOpen] = useState(false);
  return (
    <details style={{ marginTop: '4px' }} onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary style={{ cursor: 'pointer', fontSize: '0.875rem' }}>History</summary>
      {open && <History pupil={pupil} />}
    </details>
  );
};

const ClassProgress = () => {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [stuckOnly, setStuckOnly] = useState(false);

  const load = useCallback(async () => {
    try {
      const response = await api.get('/api/school/class-progress');
      setData(response.data);
      setError(null);
    } catch (err) {
      setError(extractErrorMessage(err, 'Could not load class progress.'));
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (error) return <p role="alert" style={{ color: 'var(--danger)' }}>{error}</p>;
  if (!data?.pupils) return null;

  const pupils = data.pupils.filter((p) => !stuckOnly || p.stuck_count > 0);
  const stuckTotal = data.pupils.filter((p) => p.stuck_count > 0).length;

  return (
    <section style={{ marginBottom: '24px' }} aria-labelledby="class-progress-heading">
      <div className="school-roster__bar">
        <h3 id="class-progress-heading">Lessons and assignments</h3>
        <label style={{ display: 'inline-flex', gap: '6px', alignItems: 'center', fontSize: '0.9375rem' }}>
          <input type="checkbox" checked={stuckOnly} onChange={(e) => setStuckOnly(e.target.checked)} /> Only stuck pupils ({stuckTotal})
        </label>
      </div>
      <p style={{ fontSize: '0.9375rem', color: 'var(--text-muted)', margin: '0 0 8px' }}>
        A pupil opens the next lesson by scoring 70% or more on the assignment. After {data.stuck_after} failed tries on a lesson they show as stuck. You can unlock the next lesson for them: it opens, but they still have to pass it to go further.
      </p>
      {pupils.length === 0 ? (
        <div className="card" style={{ padding: '20px', color: 'var(--gray-500)' }}>
          {stuckOnly ? 'No pupil is stuck.' : 'No pupils have started a course yet.'}
        </div>
      ) : (
        <div style={{ overflowX: 'auto' }}>
          <table className="card card--flush" style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead>
              <tr style={{ background: 'var(--surface-muted)', textAlign: 'left' }}>
                <th style={cell}>Pupil</th>
                <th style={cell}>Course</th>
                <th style={cell}>Furthest lesson</th>
                <th style={cell}>Best scores</th>
                <th style={cell}>Unlock</th>
              </tr>
            </thead>
            <tbody>
              {pupils.map((pupil) =>
                (pupil.courses.length ? pupil.courses : [null]).map((course, index) => (
                  <tr key={`${pupil.id}-${course?.id || 'none'}`} style={{ borderTop: '1px solid var(--surface-sunken)', verticalAlign: 'top' }}>
                    <td style={cell}>
                      {index === 0 && (
                        <>
                          {pupil.full_name}
                          {pupil.grade && <div style={{ fontSize: '0.875rem', color: 'var(--text-muted)' }}>{pupil.grade}</div>}
                          <HistoryToggle pupil={pupil} />
                        </>
                      )}
                    </td>
                    {course ? (
                      <>
                        <td style={cell}>
                          {course.title}
                          <div style={{ fontSize: '0.875rem', color: 'var(--text-muted)' }}>
                            {course.lessons_passed} of {course.lessons_total} passed
                          </div>
                        </td>
                        <td style={cell}>
                          {course.furthest_lesson ? `${course.furthest_lesson.number}. ${course.furthest_lesson.title}` : '-'}
                          {course.stuck.map((s) => (
                            <div key={s.id}>
                              <span style={{ ...statusBadgeStyle('assignment_due'), background: 'var(--danger-bg)' }}>Stuck</span>{' '}
                              <span style={{ fontSize: '0.875rem' }}>{s.title} ({s.failed_attempts} failed tries)</span>
                            </div>
                          ))}
                        </td>
                        <td style={cell}>
                          <ul style={{ margin: 0, paddingLeft: '16px', fontSize: '0.875rem' }}>
                            {course.lessons
                              .filter((l) => l.status !== 'locked' && l.has_assignment)
                              .map((l) => (
                                <li key={l.id}>
                                  {l.title}: {l.best_score !== null ? `${l.best_score}%` : lessonStatusLabel(l)}
                                  {l.status === 'unlocked' && ' · Unlocked by teacher'}
                                </li>
                              ))}
                          </ul>
                        </td>
                        <td style={cell}>
                          {course.next_locked ? <UnlockForm pupil={pupil} course={course} onDone={load} /> : <span style={{ fontSize: '0.875rem' }}>All open</span>}
                        </td>
                      </>
                    ) : (
                      <td style={cell} colSpan={4}>
                        <span style={{ fontSize: '0.875rem', color: 'var(--text-muted)' }}>Not enrolled in a course yet</span>
                      </td>
                    )}
                  </tr>
                )),
              )}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
};

const cell = { padding: '10px 14px', fontSize: '0.9375rem' };

export default ClassProgress;
