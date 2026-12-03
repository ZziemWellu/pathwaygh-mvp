import React, { useCallback, useEffect, useState } from 'react';
import api from '../../services/api';
import Button from '../../components/ui/Button';
import { badgeStyle, errorText, fieldStyle, statusLabel } from './shared';

// Lesson assignments: which lessons have none (those don't block pupils),
// and each lesson's questions to approve, fix or remove. Same review rules as
// practice questions: an edit makes a question a draft again, and nobody
// approves their own work. "Remove" rejects it, so pupils stop getting it.
//
// Typed-number questions mostly come from templates: each attempt gets new
// numbers. A template is written in code, so it can't be edited here; a
// reviewer reads three sample questions and approves or removes the template.

const QuestionEditor = ({ q, onCancel, onSaved }) => {
  const [form, setForm] = useState({
    type: q.type,
    question: q.question,
    options: q.options || ['', '', '', ''],
    correct_index: q.correct_index ?? 0,
    answer: q.answer ?? '',
    tolerance: q.tolerance ?? 0,
    unit: q.unit || '',
    explanation: q.explanation,
    difficulty: q.difficulty,
  });
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const set = (key, value) => setForm((prev) => ({ ...prev, [key]: value }));

  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      const payload = {
        ...form,
        answer: form.type === 'numeric' ? Number(String(form.answer).replace(',', '.')) : null,
        tolerance: Number(form.tolerance) || 0,
        unit: form.unit.trim() || null,
        options: form.type === 'mcq' ? form.options : null,
        correct_index: form.type === 'mcq' ? Number(form.correct_index) : null,
      };
      await api.put(`/api/content/assignments/questions/${q.id}`, payload);
      onSaved();
    } catch (err) {
      setError(errorText(err, 'Could not save the question.'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
      <label>Question<textarea aria-label="Question" value={form.question} onChange={(e) => set('question', e.target.value)} rows={3} style={fieldStyle} /></label>
      <label>
        Type{' '}
        <select value={form.type} onChange={(e) => set('type', e.target.value)} style={{ ...fieldStyle, width: 'auto' }}>
          <option value="mcq">Multiple choice</option>
          <option value="numeric">Typed number</option>
        </select>
      </label>
      {form.type === 'mcq' ? (
        form.options.map((option, i) => (
          <label key={i} style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
            <input type="radio" name={`correct-${q.id}`} checked={Number(form.correct_index) === i} onChange={() => set('correct_index', i)} aria-label={`Option ${i + 1} is correct`} />
            <input aria-label={`Option ${i + 1}`} value={option} onChange={(e) => set('options', form.options.map((o, j) => (j === i ? e.target.value : o)))} style={fieldStyle} />
          </label>
        ))
      ) : (
        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
          <label>Answer <input aria-label="Answer" inputMode="decimal" value={form.answer} onChange={(e) => set('answer', e.target.value)} style={{ ...fieldStyle, width: '8em' }} /></label>
          <label>Tolerance <input aria-label="Tolerance" inputMode="decimal" value={form.tolerance} onChange={(e) => set('tolerance', e.target.value)} style={{ ...fieldStyle, width: '6em' }} /></label>
          <label>Unit <input aria-label="Unit" value={form.unit} onChange={(e) => set('unit', e.target.value)} style={{ ...fieldStyle, width: '8em' }} /></label>
        </div>
      )}
      <label>Worked solution<textarea aria-label="Worked solution" value={form.explanation} onChange={(e) => set('explanation', e.target.value)} rows={3} style={fieldStyle} /></label>
      <label>
        Difficulty{' '}
        <select value={form.difficulty} onChange={(e) => set('difficulty', e.target.value)} style={{ ...fieldStyle, width: 'auto' }}>
          <option value="easy">easy</option>
          <option value="medium">medium</option>
          <option value="hard">hard</option>
        </select>
      </label>
      <div style={{ display: 'flex', gap: '8px' }}>
        <Button size="sm" onClick={save} disabled={busy}>Save as draft</Button>
        <Button size="sm" variant="secondary" onClick={onCancel}>Cancel</Button>
      </div>
      {error && <span role="alert" style={{ color: 'var(--danger)', fontSize: '0.875rem' }}>{error}</span>}
    </div>
  );
};

const QuestionCard = ({ q, onChanged }) => {
  const [editing, setEditing] = useState(false);
  const [note, setNote] = useState('');
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const decide = async (decision) => {
    setBusy(true);
    setError(null);
    try {
      await api.post(`/api/content/assignments/questions/${q.id}/review`, { decision, note: note.trim() || null });
      onChanged();
    } catch (err) {
      setError(errorText(err, 'Could not save that decision.'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="card" style={{ padding: '14px 16px', marginBottom: '10px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: '8px', flexWrap: 'wrap', fontSize: '0.875rem', color: 'var(--text-subtle)' }}>
        <span>{q.id} · {q.type === 'mcq' ? 'multiple choice' : 'typed number'} · {q.difficulty}</span>
        <span style={badgeStyle(q.review_status)}>{statusLabel(q.review_status)}</span>
      </div>
      {editing ? (
        <div style={{ marginTop: '10px' }}>
          <QuestionEditor q={q} onCancel={() => setEditing(false)} onSaved={() => { setEditing(false); onChanged(); }} />
        </div>
      ) : (
        <>
          <p style={{ fontWeight: 'bold', margin: '8px 0' }}>{q.question}</p>
          {q.type === 'mcq' ? (
            <ul style={{ margin: '0 0 8px', paddingLeft: '20px' }}>
              {q.options.map((o, i) => <li key={i} style={{ fontWeight: i === q.correct_index ? 'bold' : 'normal' }}>{o}{i === q.correct_index ? ' (correct)' : ''}</li>)}
            </ul>
          ) : (
            <p style={{ margin: '0 0 8px' }}>Answer: <strong>{q.answer}</strong>{q.unit ? ` ${q.unit}` : ''}{q.tolerance ? ` (± ${q.tolerance})` : ''}</p>
          )}
          <p style={{ margin: 0, fontSize: '0.9375rem' }}>{q.explanation}</p>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px', alignItems: 'center', marginTop: '10px' }}>
            <input aria-label="Review note" placeholder="Note (optional)" value={note} onChange={(e) => setNote(e.target.value)} style={{ ...fieldStyle, flex: '1 1 200px', width: 'auto' }} />
            <Button size="sm" disabled={busy || q.review_status === 'approved'} onClick={() => decide('approve')}>Approve</Button>
            <Button size="sm" variant="secondary" disabled={busy} onClick={() => setEditing(true)}>Edit</Button>
            <Button size="sm" variant="danger" disabled={busy || q.review_status === 'rejected'} onClick={() => decide('reject')}>Remove</Button>
          </div>
          {error && <span role="alert" style={{ color: 'var(--danger)', fontSize: '0.875rem' }}>{error}</span>}
        </>
      )}
    </div>
  );
};

const TemplateCard = ({ t, onChanged }) => {
  const [note, setNote] = useState('');
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const decide = async (decision) => {
    setBusy(true);
    setError(null);
    try {
      await api.post(`/api/content/assignments/templates/${encodeURIComponent(t.id)}/review`, { decision, note: note.trim() || null });
      onChanged();
    } catch (err) {
      setError(errorText(err, 'Could not save that decision.'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="card" style={{ padding: '14px 16px', marginBottom: '10px' }} data-testid={`template-${t.id}`}>
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: '8px', flexWrap: 'wrap', fontSize: '0.875rem', color: 'var(--text-subtle)' }}>
        <span>{t.id} · template: {t.title} · {t.difficulty}</span>
        <span style={badgeStyle(t.review_status)}>{statusLabel(t.review_status)}</span>
      </div>
      {!t.in_code && <p style={{ margin: '8px 0' }}>This template is no longer in the code, so pupils can&apos;t get it.</p>}
      <ol style={{ margin: '8px 0', paddingLeft: '20px' }}>
        {t.samples.map((sample, i) => (
          <li key={i} style={{ marginBottom: '8px' }}>
            <p style={{ fontWeight: 'bold', margin: '0 0 4px' }}>{sample.question}</p>
            <p style={{ margin: '0 0 4px' }}>Answer: <strong>{sample.answer}</strong>{sample.unit ? ` ${sample.unit}` : ''}{sample.tolerance ? ` (± ${sample.tolerance})` : ''}</p>
            <p style={{ margin: 0, fontSize: '0.9375rem' }}>{sample.explanation}</p>
          </li>
        ))}
      </ol>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px', alignItems: 'center' }}>
        <input aria-label="Review note" placeholder="Note (optional)" value={note} onChange={(e) => setNote(e.target.value)} style={{ ...fieldStyle, flex: '1 1 200px', width: 'auto' }} />
        <Button size="sm" disabled={busy || !t.in_code || t.review_status === 'approved'} onClick={() => decide('approve')}>Approve template</Button>
        <Button size="sm" variant="danger" disabled={busy || t.review_status === 'rejected'} onClick={() => decide('reject')}>Remove</Button>
      </div>
      {error && <span role="alert" style={{ color: 'var(--danger)', fontSize: '0.875rem' }}>{error}</span>}
    </div>
  );
};

const LessonTemplates = ({ lesson, onChanged }) => {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  const load = useCallback(async () => {
    try {
      const response = await api.get(`/api/content/assignments/lessons/${lesson.id}/templates`);
      setData(response.data);
    } catch (err) {
      setError(errorText(err, 'Could not load the templates.'));
    }
  }, [lesson.id]);

  useEffect(() => {
    load();
  }, [load]);

  if (error) return <p role="alert" style={{ color: 'var(--danger)' }}>{error}</p>;
  if (!data) return null;
  if (!data.templates.length) return null;
  return (
    <section style={{ marginBottom: '16px' }}>
      <h4 style={{ margin: '8px 0 4px' }}>Templates</h4>
      <p style={{ fontSize: '0.875rem', color: 'var(--text-subtle)', margin: '0 0 8px' }}>
        Each attempt gets new numbers from these. Check the three samples, then approve or remove the template.
      </p>
      {data.templates.map((t) => <TemplateCard key={t.id} t={t} onChanged={() => { load(); onChanged(); }} />)}
    </section>
  );
};

const LessonQuestions = ({ lesson, onBack, onChanged }) => {
  const [status, setStatus] = useState('');
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  const load = useCallback(async () => {
    try {
      const response = await api.get(`/api/content/assignments/lessons/${lesson.id}/questions`, { params: status ? { status } : {} });
      setData(response.data);
    } catch (err) {
      setError(errorText(err, 'Could not load the questions.'));
    }
  }, [lesson.id, status]);

  useEffect(() => {
    load();
  }, [load]);

  const changed = () => {
    load();
    onChanged();
  };

  return (
    <div>
      <Button size="sm" variant="secondary" onClick={onBack}>← All lessons</Button>
      <h3 style={{ margin: '12px 0 4px' }}>{lesson.title}</h3>
      <LessonTemplates lesson={lesson} onChanged={onChanged} />
      <h4 style={{ margin: '8px 0 4px' }}>Stored questions</h4>
      <div style={{ display: 'flex', gap: '8px', alignItems: 'center', margin: '8px 0 12px' }}>
        <label htmlFor="assignment-status">Show</label>
        <select id="assignment-status" value={status} onChange={(e) => setStatus(e.target.value)} style={{ ...fieldStyle, width: 'auto' }}>
          <option value="">all questions</option>
          <option value="pending_review">drafts</option>
          <option value="approved">approved</option>
          <option value="rejected">removed</option>
        </select>
      </div>
      {error && <p role="alert" style={{ color: 'var(--danger)' }}>{error}</p>}
      {!data && !error && <p>Loading...</p>}
      {data && (
        <>
          <p style={{ fontSize: '0.875rem', color: 'var(--text-subtle)' }}>{data.questions.length} question(s). You can&apos;t approve your own edits.</p>
          {data.questions.map((q) => <QuestionCard key={q.id} q={q} onChanged={changed} />)}
        </>
      )}
    </div>
  );
};

const AssignmentsPanel = ({ user }) => {
  const [report, setReport] = useState(null);
  const [error, setError] = useState(null);
  const [lesson, setLesson] = useState(null);
  const [message, setMessage] = useState(null);

  const load = useCallback(async () => {
    try {
      const response = await api.get('/api/content/assignments/coverage');
      setReport(response.data);
    } catch (err) {
      setError(errorText(err, 'Could not load the assignments.'));
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const toggleTestOut = async (course, enabled) => {
    try {
      await api.patch(`/api/content/assignments/courses/${course.id}/test-out`, { enabled });
      load();
    } catch (err) {
      setError(errorText(err, 'Could not change test out.'));
    }
  };

  const runImport = async () => {
    setMessage(null);
    try {
      const r = (await api.post('/api/content/assignments/import')).data;
      setMessage(`${r.added} added, ${r.updated} updated, ${r.kept_reviewed} left as a teacher had them.${r.missing_lessons.length ? ` No lesson yet for: ${r.missing_lessons.join(', ')}.` : ''}`);
      load();
    } catch (err) {
      setError(errorText(err, 'Could not import.'));
    }
  };

  if (lesson) return <LessonQuestions lesson={lesson} onBack={() => setLesson(null)} onChanged={load} />;
  if (error) return <p role="alert" style={{ color: 'var(--danger)' }}>{error}</p>;
  if (!report) return <p>Loading...</p>;

  return (
    <div>
      <p style={{ fontSize: '0.875rem', color: 'var(--text-subtle)' }}>
        Pupils open the next lesson by scoring 70% on a lesson&apos;s assignment. A lesson with no questions pupils can get doesn&apos;t block them.{' '}
        {report.serving_drafts ? 'Draft questions are being served to pupils right now (SERVE_DRAFT_QUESTIONS is on).' : 'Only approved questions reach pupils.'}
      </p>
      {user?.is_admin && (
        <p>
          <Button size="sm" variant="secondary" onClick={runImport}>Import question pools now</Button>
          {message && <span role="status" style={{ marginLeft: '8px', fontSize: '0.875rem' }}>{message}</span>}
        </p>
      )}

      <details className="card" style={{ padding: '12px 16px', marginBottom: '12px' }} open={report.lessons_without_assignment.length > 0}>
        <summary style={{ cursor: 'pointer', fontWeight: 'bold' }}>Lessons with no assignment ({report.lessons_without_assignment.length})</summary>
        <ul style={{ margin: '8px 0 0', paddingLeft: '20px' }}>
          {report.lessons_without_assignment.map((l) => (
            <li key={l.id}>{l.course.title}: {l.title}{l.questions.draft || l.templates?.draft ? ` (${l.questions.draft + (l.templates?.draft || 0)} drafts not served)` : ''}</li>
          ))}
        </ul>
      </details>

      {report.courses.map((course) => (
        <details key={course.id} className="card" style={{ padding: '12px 16px', marginBottom: '8px' }}>
          <summary style={{ cursor: 'pointer' }}>
            <strong>{course.title}</strong> <span style={{ fontSize: '0.875rem', color: 'var(--text-subtle)' }}>{course.level.toUpperCase()} · {course.lessons.length} lessons</span>
          </summary>
          {user?.is_admin && (
            <label style={{ display: 'flex', gap: '8px', alignItems: 'center', margin: '8px 0', fontSize: '0.9375rem' }}>
              <input type="checkbox" checked={course.test_out_enabled} onChange={(e) => toggleTestOut(course, e.target.checked)} />
              Test out: pupils may take an assignment before watching the lesson
            </label>
          )}
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.875rem' }}>
            <thead>
              <tr style={{ textAlign: 'left' }}>
                <th style={cell}>Lesson</th>
                <th style={cell}>Approved</th>
                <th style={cell}>Draft</th>
                <th style={cell}>Removed</th>
                <th style={cell}>Templates</th>
                <th style={cell} />
              </tr>
            </thead>
            <tbody>
              {course.lessons.map((l) => (
                <tr key={l.id}>
                  <td style={cell}>{l.title}</td>
                  <td style={cell}>{l.questions.approved}</td>
                  <td style={cell}>{l.questions.draft}</td>
                  <td style={cell}>{l.questions.rejected}</td>
                  <td style={cell}>{l.templates ? `${l.templates.approved} approved, ${l.templates.draft} draft` : '0'}</td>
                  <td style={cell}>
                    <Button size="sm" variant="secondary" onClick={() => setLesson(l)}>Questions</Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      ))}
    </div>
  );
};

const cell = { padding: '6px 8px', borderBottom: '1px solid var(--border)', verticalAlign: 'top' };

export default AssignmentsPanel;
