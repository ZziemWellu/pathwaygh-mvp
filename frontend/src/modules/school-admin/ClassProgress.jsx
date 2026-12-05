import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Download } from 'lucide-react';
import api, { extractErrorMessage } from '../../services/api';
import { formatDate, formatDayMonth } from '../../utils/date';
import Button from '../../components/ui/Button';

// Class progress, for school staff: one class and one course at a time.
// Who is stuck (3 failed tries on a lesson) comes first, with unlocking the
// next lesson for them; then each pupil's best score on each lesson. The
// server decides who is stuck and keeps who unlocked what, when and why.
// A unit (Number, Algebra, Handling Data...) can be opened for a whole class
// when the scheme of work is on it: its first lesson opens for them.

const plural = (count, one, many = `${one}s`) => `${count} ${count === 1 ? one : many}`;

// The lesson after the one a pupil is stuck on. Older responses had no
// `next` on stuck entries, so fall back to the course's first locked lesson.
const targetFor = (course, item) => (item && item.next !== undefined ? item.next : course.next_locked);

const UnlockForm = ({ pupil, course, item, onDone }) => {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const target = targetFor(course, item);
  const inputId = `unlock-${pupil.id}-${course.id}-${target?.id || 'none'}`;

  const save = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.post(`/api/school/students/${pupil.id}/unlock`, { lesson_id: target.id, reason: reason.trim() });
      setOpen(false);
      setReason('');
      onDone();
    } catch (err) {
      setError(extractErrorMessage(err, 'Could not unlock the lesson.'));
    } finally {
      setBusy(false);
    }
  };

  if (!target) return <span className="cp-small cp-muted">Last lesson in the course</span>;
  if (target.open) {
    const by = target.unlock?.by;
    const on = target.unlock?.at ? formatDayMonth(target.unlock.at) : null;
    return (
      <span className="cp-small cp-muted">
        {target.unlock ? `${target.title} unlocked${by ? ` by ${by}` : ''}${on ? ` on ${on}` : ''}` : `${target.title} is open`}
      </span>
    );
  }
  if (!open) {
    return (
      <Button size="sm" variant="secondary" onClick={() => setOpen(true)}>
        Unlock next lesson
      </Button>
    );
  }
  return (
    <form className="cp-unlock-form" onSubmit={save}>
      <label className="cp-label" htmlFor={inputId}>
        Why are you unlocking {target.title} for {pupil.full_name}?
      </label>
      <input
        id={inputId}
        className="form-input"
        aria-label={`Reason for unlocking ${target.title} for ${pupil.full_name}`}
        required
        minLength={3}
        maxLength={255}
        value={reason}
        onChange={(e) => setReason(e.target.value)}
      />
      <p className="cp-help">Required. The school can see who unlocked what and why.</p>
      <div className="cp-buttons">
        <Button size="sm" type="submit" disabled={busy || reason.trim().length < 3}>
          {busy ? 'Saving…' : 'Unlock'}
        </Button>
        <Button size="sm" variant="ghost" onClick={() => setOpen(false)}>
          Cancel
        </Button>
      </div>
      {error && <p role="alert" className="cp-error">{error}</p>}
    </form>
  );
};

// One line: which units are open for this class, and a way to open another.
const UnitsLine = ({ grade, course, units, openings, onDone }) => {
  const [unitId, setUnitId] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const open = openings.filter((o) => o.grade === grade && o.course.id === course.id);
  const closed = units.filter((u) => !open.some((o) => o.unit.id === u.id));
  const chosen = unitId || closed[0]?.id || '';

  const send = async (request) => {
    setBusy(true);
    setError(null);
    try {
      await request();
      setUnitId('');
      onDone();
    } catch (err) {
      setError(extractErrorMessage(err, 'Could not change the units.'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="card cp-units" data-testid="units-line">
      <p>
        <strong>Units open for {grade}:</strong>{' '}
        {open.length === 0
          ? 'none. Lessons open in course order.'
          : open.map((o, i) => (
            <React.Fragment key={o.id}>
              {i > 0 && '; '}
              {o.unit.name} (opened by {o.by || 'a staff member'}, {formatDayMonth(o.at)}){' '}
              <button type="button" className="cp-link-button" disabled={busy} onClick={() => send(() => api.delete(`/api/school/unit-openings/${o.id}`))} aria-label={`Close ${o.unit.name} for ${grade}`}>
                Close
              </button>
            </React.Fragment>
          ))}
      </p>
      {closed.length > 0 && (
        <form className="cp-units__form" onSubmit={(e) => { e.preventDefault(); send(() => api.post('/api/school/unit-openings', { grade, course_id: course.id, unit_id: chosen })); }}>
          <label className="visually-hidden" htmlFor="cp-unit">Unit to open for {grade}</label>
          <select id="cp-unit" className="form-select" value={chosen} onChange={(e) => setUnitId(e.target.value)}>
            {closed.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}
          </select>
          <Button size="sm" variant="secondary" type="submit" disabled={busy || !chosen}>
            Open for {grade}
          </Button>
        </form>
      )}
      {error && <p role="alert" className="cp-error">{error}</p>}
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
  if (error) return <p role="alert" className="cp-error">{error}</p>;
  if (!data) return <p className="cp-small">Loading...</p>;
  return (
    <div className="cp-history">
      {(data.unlocks || []).length > 0 && (
        <>
          <strong>Unlocks</strong>
          <ul>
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
        <p>None yet.</p>
      ) : (
        <ul>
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
    <details className="cp-history-toggle" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>History</summary>
      {open && <History pupil={pupil} />}
    </details>
  );
};

// One cell of the score table. Colour is never the only signal: each cell
// also says in words (for screen readers) what the number means.
export const ScoreCell = ({ lesson }) => {
  // Done before assignments started: shown as "done", never as a pass.
  if (lesson.opened_before_assignments) {
    return <span className="cp-score cp-score--before">done<span className="visually-hidden"> before assignments</span></span>;
  }
  if (lesson.passed) {
    return (
      <span className="cp-score cp-score--passed">
        {lesson.best_score ?? '✓'}
        <span className="visually-hidden">{lesson.best_score !== null && lesson.best_score !== undefined ? '%' : ''}, passed</span>
      </span>
    );
  }
  if (lesson.attempts > 0) {
    return (
      <span className="cp-score cp-score--tried">
        {lesson.best_score ?? 0}
        <span className="visually-hidden">%, not passed yet</span>
      </span>
    );
  }
  return (
    <span className="cp-score cp-score--none">
      –<span className="visually-hidden">{lesson.status === 'locked' ? 'not reached' : 'not tried'}</span>
    </span>
  );
};

const lastActive = (value) => (value ? formatDate(value) : '–');

const ClassProgress = () => {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [grade, setGrade] = useState('');
  const [courseId, setCourseId] = useState('');
  const [downloading, setDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState(null);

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

  const pupils = useMemo(() => data?.pupils || [], [data]);
  const grades = useMemo(() => [...new Set(pupils.map((p) => p.grade).filter(Boolean))].sort(), [pupils]);
  const courses = useMemo(() => {
    const seen = new Map();
    pupils.forEach((p) => p.courses.forEach((c) => !seen.has(c.id) && seen.set(c.id, c.title)));
    return [...seen.entries()].map(([id, title]) => ({ id, title })).sort((a, b) => a.title.localeCompare(b.title));
  }, [pupils]);

  const activeGrade = grade === '' ? grades[0] || 'all' : grade;
  const activeCourse = courseId || courses[0]?.id || '';

  if (error) return <p role="alert" style={{ color: 'var(--danger)' }}>{error}</p>;
  if (!data) return <p className="cp-muted" role="status">Loading...</p>;

  const inClass = pupils.filter((p) => activeGrade === 'all' || p.grade === activeGrade);
  const rows = inClass
    .map((pupil) => ({ pupil, course: pupil.courses.find((c) => c.id === activeCourse) }))
    .filter((row) => row.course);
  const lessons = rows[0]?.course.lessons || [];
  const stuck = rows.flatMap(({ pupil, course }) =>
    course.stuck.map((s) => ({ pupil, course, item: s, lesson: course.lessons.find((l) => l.id === s.id) || s, number: course.lessons.findIndex((l) => l.id === s.id) + 1 })),
  ).sort((a, b) => Number(Boolean(a.item.helped)) - Number(Boolean(b.item.helped))); // still stuck first, helped after
  // A pupil whose next lesson a teacher has already opened still shows in
  // the list (with who opened it) but isn't counted as stuck.
  const stuckPupils = new Set(stuck.filter((s) => !s.item.helped).map((s) => s.pupil.id)).size;
  const courseTitle = courses.find((c) => c.id === activeCourse)?.title;
  const classLabel = activeGrade === 'all' ? 'All classes' : activeGrade;

  const download = async () => {
    setDownloading(true);
    setDownloadError(null);
    try {
      const params = { course: activeCourse };
      if (activeGrade !== 'all') params.grade = activeGrade;
      const response = await api.get('/api/school/class-progress/export.csv', { params, responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([response.data], { type: 'text/csv' }));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `${classLabel}-${courseTitle || activeCourse}.csv`.replace(/\s+/g, '-'));
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setDownloadError(
        err.response?.status === 402
          ? 'Downloading the table is part of the school licence.'
          : 'Could not download the spreadsheet. Please try again.',
      );
    } finally {
      setDownloading(false);
    }
  };

  return (
    <section aria-labelledby="class-progress-heading" className="class-progress">
      <div className="school-roster__bar">
        <div>
          <h3 id="class-progress-heading">Class progress{courseTitle ? `: ${classLabel} · ${courseTitle}` : ''}</h3>
          <p className="cp-muted cp-small" style={{ margin: '2px 0 0' }}>
            {plural(rows.length, 'pupil')} · {stuckPupils ? `${stuckPupils} stuck` : 'nobody stuck'} · pass mark 70%
          </p>
        </div>
      </div>

      <div className="card cp-filters">
        <div className="cp-field">
          <label className="cp-label" htmlFor="cp-class">Class</label>
          <select id="cp-class" className="form-select" value={activeGrade} onChange={(e) => setGrade(e.target.value)}>
            {grades.map((g) => <option key={g} value={g}>{g}</option>)}
            <option value="all">All classes</option>
          </select>
        </div>
        <div className="cp-field">
          <label className="cp-label" htmlFor="cp-course">Course</label>
          <select id="cp-course" className="form-select" value={activeCourse} onChange={(e) => setCourseId(e.target.value)} disabled={!courses.length}>
            {courses.map((c) => <option key={c.id} value={c.id}>{c.title}</option>)}
          </select>
        </div>
        <Button variant="secondary" icon={Download} onClick={download} disabled={downloading || !rows.length}>
          {downloading ? 'Preparing…' : 'Download class progress'}
        </Button>
      </div>
      {downloadError && <p role="alert" className="cp-error">{downloadError}</p>}
      {activeGrade !== 'all' && activeCourse && (data.units?.[activeCourse] || []).length > 0 && (
        <UnitsLine grade={activeGrade} course={{ id: activeCourse }} units={data.units[activeCourse]} openings={data.unit_openings || []} onDone={load} />
      )}

      {!rows.length ? (
        <div className="card" style={{ padding: '20px', color: 'var(--text-muted)' }}>No pupil in {classLabel} has started {courseTitle || 'a course'} yet.</div>
      ) : (
        <>
          <section aria-labelledby="cp-stuck" className="card cp-stuck">
            <h4 id="cp-stuck" className="cp-section-title">Stuck</h4>
            <p className="cp-muted cp-small">
              After {data.stuck_after} tries without passing, a pupil shows here. Unlocking opens the next lesson; they still have to pass it to go further.
            </p>
            {stuck.length === 0 ? (
              <p className="cp-muted">Nobody is stuck.</p>
            ) : (
              <ul className="cp-stuck-list">
                {stuck.map(({ pupil, course, item, lesson, number }) => (
                  <li key={`${pupil.id}-${lesson.id}`} className="cp-stuck-row">
                    <div className="cp-stuck-row__main">
                      <span className="cp-stuck-row__name">
                        {pupil.full_name} {item.helped ? <span className="cp-small cp-muted">Helped</span> : <span className="cp-stuck-badge">Stuck</span>}
                      </span>
                      <span className="cp-small">Lesson {number}: {lesson.title}</span>
                      <span className="cp-small cp-stuck-row__tries">
                        {plural(lesson.attempts ?? lesson.failed_attempts, 'attempt')} · best {lesson.best_score ?? 0}%
                      </span>
                    </div>
                    <div className="cp-stuck-row__end">
                      <UnlockForm pupil={pupil} course={course} item={item} onDone={load} />
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section aria-labelledby="cp-table">
            <h4 id="cp-table" className="cp-section-title">Best score per lesson</h4>
            <p className="cp-muted cp-small">
              <span className="cp-score cp-score--passed">Green</span>: passed. <span className="cp-score cp-score--tried">Orange</span>: tried, not passed yet. –: not reached. done: finished before assignments started.
            </p>
            <div className="cp-table-wrap" tabIndex={0} role="region" aria-labelledby="cp-table">
              <table className="card card--flush cp-table">
                <thead>
                  <tr>
                    <th scope="col">Pupil</th>
                    {lessons.map((lesson, i) => (
                      <th key={lesson.id} scope="col" className="cp-num" title={lesson.title}>
                        <span aria-hidden="true">L{i + 1}</span>
                        <span className="visually-hidden">Lesson {i + 1}: {lesson.title}</span>
                      </th>
                    ))}
                    <th scope="col">Last active</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map(({ pupil, course }) => (
                    <tr key={pupil.id}>
                      <th scope="row">
                        {pupil.full_name}
                        <HistoryToggle pupil={pupil} />
                      </th>
                      {course.lessons.map((lesson) => (
                        <td key={lesson.id} className="cp-num">
                          <ScoreCell lesson={lesson} />
                        </td>
                      ))}
                      <td className="cp-nowrap">{lastActive(pupil.last_active)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </section>
  );
};

export default ClassProgress;
