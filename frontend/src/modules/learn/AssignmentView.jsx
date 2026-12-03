import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { CheckCircle2, TriangleAlertIcon, XCircle } from 'lucide-react';
import api, { extractErrorMessage } from '../../services/api';
import Button from '../../components/ui/Button';
import AskTutorButton from '../../components/ai/AskTutorButton';

// A lesson's assignment: one question at a time, then the score and the
// worked solutions. The server picks the questions, marks the answers and
// decides whether the next lesson opens; nothing here works out a score.
// Pupil copy is short and plain, for a 12-year-old reading English as a
// second language.

const secondsUntil = (iso) => Math.max(0, Math.ceil((new Date(iso).getTime() - Date.now()) / 1000));

const WaitNotice = ({ wait, courseId, lessonId, onOver }) => {
  const [seconds, setSeconds] = useState(() => secondsUntil(wait.wait_until));
  useEffect(() => {
    if (seconds <= 0) {
      onOver?.();
      return undefined;
    }
    const timer = setTimeout(() => setSeconds(secondsUntil(wait.wait_until)), 1000);
    return () => clearTimeout(timer);
  }, [seconds, wait.wait_until, onOver]);
  const minutes = Math.floor(seconds / 60);
  const rest = String(seconds % 60).padStart(2, '0');
  return (
    <p role="status" style={noteStyle}>
      Take a short break. You can try again in {minutes}:{rest}, or{' '}
      <Link to={`/learn/${courseId}/lessons/${lessonId}`}>go back to the lesson</Link> first.
    </p>
  );
};

const QuestionStep = ({ question, index, total, value, onChange, lessonId }) => (
  <div>
    <p style={{ margin: '0 0 6px', fontSize: '0.9375rem', color: 'var(--text-muted)' }} data-testid="question-progress">
      Question {index + 1} of {total}
    </p>
    <div aria-hidden="true" style={{ height: '6px', background: 'var(--surface-sunken)', borderRadius: '3px', marginBottom: '16px' }}>
      <div style={{ width: `${((index + 1) / total) * 100}%`, height: '100%', background: 'var(--primary)', borderRadius: '3px' }} />
    </div>
    {question.is_draft && (
      <p role="note" style={{ ...noteStyle, marginTop: 0 }}>A teacher hasn&apos;t checked this question yet.</p>
    )}
    <fieldset style={{ border: 'none', padding: 0, margin: 0 }}>
      <legend style={{ fontWeight: 600, marginBottom: '12px', fontSize: '1.0625rem', lineHeight: 1.5 }}>{question.question}</legend>
      {question.type === 'mcq' ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          {question.options.map((option, position) => (
            <label
              key={position}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '10px',
                padding: '12px 14px',
                borderRadius: '8px',
                border: `2px solid ${value === position ? 'var(--primary)' : 'var(--border)'}`,
                background: value === position ? 'var(--primary-bg)' : 'white',
                cursor: 'pointer',
              }}
            >
              <input type="radio" name={`q-${question.id}`} checked={value === position} onChange={() => onChange(position)} />
              <span>{option}</span>
            </label>
          ))}
        </div>
      ) : (
        <label style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
          <input
            type="text"
            inputMode="decimal"
            autoComplete="off"
            aria-label="Your answer"
            value={value ?? ''}
            onChange={(e) => onChange(e.target.value)}
            style={{ padding: '10px 12px', fontSize: '1.0625rem', border: '1px solid var(--border)', borderRadius: '8px', width: '10em', maxWidth: '100%' }}
          />
          {question.unit && <span>{question.unit}</span>}
        </label>
      )}
    </fieldset>
    <div style={{ marginTop: '16px' }}>
      <AskTutorButton key={question.id} context={{ lessonId, questionId: question.id, mode: 'assignment' }} />
    </div>
  </div>
);

const Results = ({ result, courseId, lessonId, onRetry, retryError, wait, onWaitOver }) => {
  const wrong = result.results.filter((r) => !r.is_correct);
  const [seen, setSeen] = useState(result.solutions_seen || wrong.length === 0);

  const markSeen = async () => {
    if (seen) return;
    try {
      await api.post(`/api/learn/assignment-attempts/${result.attempt_id}/solutions-seen`);
      setSeen(true);
    } catch {
      // Leave Try again off; the pupil can open the solutions again.
    }
  };

  const nextLesson = result.next_lesson;
  return (
    <div data-testid="assignment-results">
      <div
        style={{
          padding: '16px',
          marginBottom: '20px',
          borderRadius: '12px',
          textAlign: 'center',
          background: result.passed ? 'var(--primary-bg)' : 'var(--warning-bg)',
          border: `1px solid ${result.passed ? 'var(--primary-border)' : 'var(--warning-border)'}`,
        }}
      >
        <div style={{ fontSize: '1.625rem', fontWeight: 'bold', color: result.passed ? 'var(--primary)' : 'var(--warning)' }} data-testid="assignment-score">
          {result.score}%
        </div>
        <div style={{ fontSize: '0.9375rem' }}>{result.correct_count} of {result.total_questions} right</div>
        <p style={{ margin: '8px 0 0', fontWeight: 600 }} data-testid="assignment-verdict">
          {result.passed
            ? 'You passed. The next lesson is open.'
            : `Not yet. You need ${result.pass_mark}% to pass.`}
        </p>
        {!result.passed && result.stuck && (
          <p style={{ margin: '6px 0 0', fontSize: '0.9375rem' }}>Your teacher can see this is hard for you and can help.</p>
        )}
      </div>

      {wrong.length > 0 && (
        <details
          className="card"
          style={{ padding: '14px 16px', marginBottom: '16px' }}
          onToggle={(e) => e.currentTarget.open && markSeen()}
          data-testid="worked-solutions"
        >
          <summary style={{ cursor: 'pointer', fontWeight: 'bold' }}>
            Worked solutions for the {wrong.length} you got wrong
          </summary>
          {wrong.map((r) => (
            <div key={r.id} style={{ marginTop: '14px', paddingTop: '12px', borderTop: '1px solid var(--border)' }}>
              <p style={{ margin: '0 0 6px', fontWeight: 600 }}>{r.question}</p>
              <p style={{ margin: '0 0 4px', fontSize: '0.9375rem' }}>
                <XCircle size={14} color="var(--danger)" aria-hidden="true" /> Your answer: {r.your_answer ?? 'no answer'}
              </p>
              <p style={{ margin: '0 0 6px', fontSize: '0.9375rem' }}>
                <CheckCircle2 size={14} color="var(--primary)" aria-hidden="true" /> Right answer: {r.correct_answer}
              </p>
              <p style={{ margin: 0, fontSize: '0.9375rem', background: 'var(--surface-muted)', padding: '10px 12px', borderRadius: '8px' }}>{r.explanation}</p>
            </div>
          ))}
        </details>
      )}

      {!result.passed && !seen && <p style={noteStyle}>Open the worked solutions above before you try again.</p>}
      {!result.passed && seen && wait && <WaitNotice wait={wait} courseId={courseId} lessonId={lessonId} onOver={onWaitOver} />}
      {retryError && <p role="alert" style={{ color: 'var(--danger)' }}>{retryError}</p>}

      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
        {result.passed ? (
          nextLesson?.open ? (
            <Link to={`/learn/${courseId}/lessons/${nextLesson.id}`} className="btn btn-primary" data-testid="next-lesson">
              Next lesson: {nextLesson.title}
            </Link>
          ) : (
            <Link to={`/learn/${courseId}`} className="btn btn-primary">Back to the course</Link>
          )
        ) : (
          <Button onClick={onRetry} disabled={!seen || Boolean(wait)} data-testid="try-again">Try again</Button>
        )}
        <Link to={`/learn/${courseId}/lessons/${lessonId}`} className="btn btn-secondary">Back to the lesson</Link>
      </div>
    </div>
  );
};

const AssignmentView = () => {
  const { courseId, lessonId } = useParams();
  const [overview, setOverview] = useState(null);
  const [attempt, setAttempt] = useState(null);
  const [answers, setAnswers] = useState({});
  const [step, setStep] = useState(0);
  const [result, setResult] = useState(null);
  const [wait, setWait] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    try {
      const response = await api.get(`/api/learn/lessons/${lessonId}/assignment`);
      const data = response.data;
      setOverview(data);
      setWait(data.blocked?.code === 'wait' ? data.blocked : null);
      if (data.in_progress) {
        setAttempt(data.in_progress);
        setResult(null);
      } else if (data.last_result && !data.last_result.passed && data.blocked?.code !== 'not_watched') {
        // Back after a failed try: show it again, with its solutions.
        setResult({ ...data.last_result, next_lesson: data.next_lesson, stuck: data.stuck });
      }
    } catch (err) {
      const detail = err.response?.data?.detail;
      setError(detail?.message || extractErrorMessage(err, 'Could not load the assignment.'));
    }
  }, [lessonId]);

  useEffect(() => {
    load();
  }, [load]);

  const start = async () => {
    setBusy(true);
    setError(null);
    try {
      const response = await api.post(`/api/learn/lessons/${lessonId}/assignment/attempts`);
      setAttempt(response.data.attempt);
      setAnswers({});
      setStep(0);
      setResult(null);
      setWait(null);
    } catch (err) {
      const detail = err.response?.data?.detail;
      if (detail?.code === 'wait') setWait(detail);
      else setError(detail?.message || extractErrorMessage(err, 'Could not start the assignment.'));
    } finally {
      setBusy(false);
    }
  };

  const handIn = async () => {
    setBusy(true);
    setError(null);
    try {
      const response = await api.post(`/api/learn/assignment-attempts/${attempt.id}/submit`, { answers });
      setResult(response.data);
      setWait(response.data.wait || null);
      setAttempt(null);
      window.scrollTo?.(0, 0);
    } catch (err) {
      setError(extractErrorMessage(err, 'Could not hand in your answers. Please try again.'));
    } finally {
      setBusy(false);
    }
  };

  const header = (
    <>
      <Link to={`/learn/${courseId}/lessons/${lessonId}`} style={{ color: 'var(--primary)', fontSize: '0.9375rem' }}>← Back to the lesson</Link>
      <h2 style={{ color: 'var(--primary)', margin: '12px 0 16px 0' }}>Assignment{overview ? `: ${overview.lesson.title}` : ''}</h2>
    </>
  );

  if (!overview && !error) return <div style={{ textAlign: 'center', padding: '40px' }}>Loading...</div>;

  if (result) {
    return (
      <div style={pageStyle}>
        {header}
        <Results
          key={result.attempt_id}
          result={result}
          courseId={courseId}
          lessonId={lessonId}
          onRetry={start}
          retryError={error}
          wait={wait}
          onWaitOver={() => setWait(null)}
        />
      </div>
    );
  }

  if (attempt) {
    const questions = attempt.questions;
    const question = questions[step];
    const last = step === questions.length - 1;
    const unanswered = questions.filter((q) => answers[q.id] === undefined || answers[q.id] === '').length;
    return (
      <div style={pageStyle}>
        {header}
        <div className="card" style={{ padding: '20px' }}>
          <QuestionStep
            question={question}
            index={step}
            total={questions.length}
            value={answers[question.id]}
            onChange={(value) => setAnswers((prev) => ({ ...prev, [question.id]: value }))}
            lessonId={lessonId}
          />
          <div style={{ display: 'flex', justifyContent: 'space-between', gap: '8px', marginTop: '20px', flexWrap: 'wrap' }}>
            <Button variant="secondary" onClick={() => setStep((s) => s - 1)} disabled={step === 0}>Back</Button>
            {last ? (
              <Button onClick={handIn} disabled={busy} data-testid="hand-in">{busy ? 'Marking…' : 'Hand in'}</Button>
            ) : (
              <Button onClick={() => setStep((s) => s + 1)} data-testid="next-question">Next</Button>
            )}
          </div>
          {last && unanswered > 0 && (
            <p style={noteStyle}>You have not answered {unanswered} {unanswered === 1 ? 'question' : 'questions'}. An empty answer is marked wrong.</p>
          )}
          {error && <p role="alert" style={{ color: 'var(--danger)' }}>{error}</p>}
        </div>
      </div>
    );
  }

  const blocked = overview?.blocked;
  return (
    <div style={pageStyle}>
      {header}
      <div className="card" style={{ padding: '20px' }}>
        {error && (
          <p role="alert" style={{ color: 'var(--danger)' }}>
            <TriangleAlertIcon className="icon-inline" size="1em" aria-hidden="true" /> {error}
          </p>
        )}
        {overview && (
          <>
            <p style={{ marginTop: 0 }}>
              {overview.questions_per_attempt} questions, one at a time. Get {overview.pass_mark}% or more to open the next lesson.
            </p>
            {overview.passed && <p style={noteStyle}>You passed this already. This try is for practice.</p>}
            {overview.test_out && <p style={noteStyle}>You can take this before you watch the lesson. If you pass, the lesson counts as done.</p>}
            {wait && <WaitNotice wait={wait} courseId={courseId} lessonId={lessonId} onOver={() => setWait(null)} />}
            {blocked && blocked.code !== 'wait' && <p style={noteStyle}>{blocked.message}</p>}
            <Button onClick={start} disabled={busy || Boolean(wait) || (blocked && blocked.code !== 'wait')} data-testid="begin-assignment">
              Start
            </Button>
          </>
        )}
      </div>
    </div>
  );
};

const pageStyle = { maxWidth: '720px', margin: '0 auto', padding: '20px' };
const noteStyle = { margin: '12px 0', padding: '10px 14px', background: 'var(--warning-bg)', borderRadius: '8px', fontSize: '0.9375rem' };

export default AssignmentView;
