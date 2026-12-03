import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { CheckCircle2, TriangleAlertIcon, XCircle } from 'lucide-react';
import api, { extractErrorMessage } from '../../services/api';
import Button from '../../components/ui/Button';
import AskTutorButton from '../../components/ai/AskTutorButton';
import ReportProblem from '../../components/common/ReportProblem';
import './Assignment.css';

// A lesson's assignment: one question at a time, then the score and the
// worked solutions. The server picks the questions, marks the answers and
// decides whether the next lesson opens; nothing here works out a score.
// Pupil copy is short and plain, for a 12-year-old reading English as a
// second language.

const secondsUntil = (iso) => Math.max(0, Math.ceil((new Date(iso).getTime() - Date.now()) / 1000));

const isCedis = (unit) => /cedi|gh₵|ghs/i.test(unit || '');

const WaitNotice = ({ wait, onOver }) => {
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
    <p role="status" className="assignment-note" data-testid="wait-notice">
      Take a short break. You can try again in {minutes}:{rest}. Going back to the lesson first lets you try again now.
    </p>
  );
};

// "Question 3 of 10" and one segment per question.
const QuestionProgress = ({ index, total }) => (
  <div className="q-progress">
    <p className="q-progress__label" data-testid="question-progress">
      Question {index + 1} of {total}
    </p>
    <div className="q-progress__bar" aria-hidden="true">
      {Array.from({ length: total }, (_, i) => (
        <span key={i} className={i <= index ? 'is-done' : undefined} />
      ))}
    </div>
  </div>
);

const QuestionStep = ({ question, index, total, value, onChange }) => {
  const inputId = `answer-${question.id}`;
  const cedis = isCedis(question.unit);
  return (
    <div>
      <QuestionProgress index={index} total={total} />
      {question.is_draft && (
        <p role="note" className="assignment-note">
          A teacher hasn&apos;t checked this question yet.
        </p>
      )}
      <fieldset className="question">
        <legend className="question__text">{question.question}</legend>
        {question.type === 'mcq' ? (
          <div className="options">
            {question.options.map((option, position) => (
              <label key={position} className={`option${value === position ? ' is-selected' : ''}`}>
                <input
                  type="radio"
                  name={`q-${question.id}`}
                  checked={value === position}
                  onChange={() => onChange(position)}
                />
                <span>{option}</span>
              </label>
            ))}
          </div>
        ) : (
          <div className="field">
            <label htmlFor={inputId} className="field__label">
              Your answer
            </label>
            <div className="number-input">
              {cedis && (
                <span className="number-input__affix" aria-hidden="true">
                  GH₵
                </span>
              )}
              <input
                id={inputId}
                type="text"
                inputMode="decimal"
                autoComplete="off"
                aria-describedby={`${inputId}-help`}
                value={value ?? ''}
                onChange={(e) => onChange(e.target.value)}
              />
              {question.unit && !cedis && (
                <span className="number-input__affix" aria-hidden="true">
                  {question.unit}
                </span>
              )}
            </div>
            <span id={`${inputId}-help`} className="field__help">
              Type a number{question.unit ? ` in ${cedis ? 'Ghana cedis' : question.unit}` : ''}. Use a point for
              decimals, like 8.4
            </span>
          </div>
        )}
      </fieldset>
    </div>
  );
};

const ScoreCircle = ({ result }) => (
  <div className="score-circle" data-testid="assignment-score">
    <span className="score-circle__value">
      {result.correct_count}/{result.total_questions}
    </span>
    <span className="visually-hidden"> right, {result.score}%</span>
  </div>
);

const MissedQuestion = ({ item }) => (
  <li className="missed">
    <p className="missed__question">{item.question}</p>
    <p className="missed__wrong">
      <XCircle size={16} className="icon-inline" aria-hidden="true" />{' '}
      {item.your_answer === null || item.your_answer === undefined ? 'No answer' : `You wrote ${item.your_answer}`}
    </p>
    <p className="missed__right">
      <CheckCircle2 size={16} className="icon-inline" aria-hidden="true" /> Answer {item.correct_answer}
    </p>
    <div className="missed__explanation">{item.explanation}</div>
  </li>
);

const Results = ({ result, courseId, lessonId, onRetry, retryError, wait, onWaitOver }) => {
  const wrong = result.results.filter((r) => !r.is_correct);
  const [seen, setSeen] = useState(result.solutions_seen || wrong.length === 0);
  const endRef = useRef(null);
  const lessonPath = `/learn/${courseId}/lessons/${lessonId}`;
  const nextLesson = result.next_lesson;
  const nextName = nextLesson?.number ? `Lesson ${nextLesson.number}` : 'the next lesson';
  const need = Math.ceil((result.pass_mark / 100) * result.total_questions);

  const markSeen = useCallback(async () => {
    try {
      await api.post(`/api/learn/assignment-attempts/${result.attempt_id}/solutions-seen`);
      setSeen(true);
    } catch {
      // Leave Try again off; scrolling past the solutions again retries.
    }
  }, [result.attempt_id]);

  // Try again opens once the pupil has scrolled past the worked solutions.
  useEffect(() => {
    if (seen || result.passed || !endRef.current) return undefined;
    if (typeof IntersectionObserver === 'undefined') {
      markSeen();
      return undefined;
    }
    const observer = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) {
        observer.disconnect();
        markSeen();
      }
    });
    observer.observe(endRef.current);
    return () => observer.disconnect();
  }, [seen, result.passed, markSeen]);

  if (result.passed) {
    return (
      <div data-testid="assignment-results" className="result">
        <div className="result__banner is-passed">
          <ScoreCircle result={result} />
          <h2 className="result__verdict" data-testid="assignment-verdict">
            {nextLesson?.open
              ? `Passed. ${nextLesson.number ? `Lesson ${nextLesson.number}` : 'The next lesson'} is open.`
              : 'Passed.'}
          </h2>
          <p className="result__meta">
            {result.score}% · you needed {result.pass_mark}%
          </p>
        </div>
        <div className="assignment-actions">
          {nextLesson?.open ? (
            <Link
              to={`/learn/${courseId}/lessons/${nextLesson.id}`}
              className="btn btn-primary"
              data-testid="next-lesson"
            >
              Next lesson
            </Link>
          ) : (
            <Link to={`/learn/${courseId}`} className="btn btn-primary">
              Back to the course
            </Link>
          )}
          <Link to={lessonPath} className="btn btn-secondary">
            Go back to the lesson
          </Link>
        </div>
        {wrong.length > 0 && (
          <details className="card result__missed" data-testid="worked-solutions">
            <summary>The questions you missed ({wrong.length})</summary>
            <ol className="missed-list">
              {wrong.map((item) => (
                <MissedQuestion key={item.id} item={item} />
              ))}
            </ol>
          </details>
        )}
      </div>
    );
  }

  return (
    <div data-testid="assignment-results" className="result">
      <div className="result__banner is-not-passed">
        <ScoreCircle result={result} />
        <h2 className="result__verdict" data-testid="assignment-verdict">
          Not passed yet
        </h2>
        <p className="result__meta">
          You need {need} out of {result.total_questions} to open {nextName}.
          {wrong.length > 0 && ` Read how to get the ${wrong.length} you missed, then try again.`}
        </p>
        {result.stuck && <p className="result__meta">Your teacher can see this is hard for you and can help.</p>}
      </div>

      {wait && <WaitNotice wait={wait} onOver={onWaitOver} />}

      {wrong.length > 0 && (
        <section className="card result__solutions" aria-labelledby="missed-title" data-testid="worked-solutions">
          <h3 id="missed-title">The questions you missed</h3>
          <ol className="missed-list">
            {wrong.map((item) => (
              <MissedQuestion key={item.id} item={item} />
            ))}
          </ol>
          <div ref={endRef} data-testid="solutions-end" />
        </section>
      )}

      {!seen && <p className="assignment-note">Read the worked solutions to the end. Then you can try again.</p>}
      {retryError && (
        <p role="alert" className="assignment-error">
          {retryError}
        </p>
      )}

      <div className="assignment-actions">
        {wait ? (
          <>
            <Link to={lessonPath} className="btn btn-primary">
              Go back to the lesson
            </Link>
            <Button variant="secondary" onClick={onRetry} disabled data-testid="try-again">
              Try again with new questions
            </Button>
          </>
        ) : (
          <>
            <Button onClick={onRetry} disabled={!seen} data-testid="try-again">
              Try again with new questions
            </Button>
            <Link to={lessonPath} className="btn btn-secondary">
              Go back to the lesson
            </Link>
          </>
        )}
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
  const [attemptNumber, setAttemptNumber] = useState(1);

  const load = useCallback(async () => {
    setError(null);
    try {
      const response = await api.get(`/api/learn/lessons/${lessonId}/assignment`);
      const data = response.data;
      setOverview(data);
      setWait(data.blocked?.code === 'wait' ? data.blocked : null);
      const done = data.attempts || 0;
      if (data.in_progress) {
        setAttempt(data.in_progress);
        setAttemptNumber(done + 1);
        setResult(null);
      } else if (data.last_result && !data.last_result.passed && data.blocked?.code !== 'not_watched') {
        // Back after a failed try: show it again, with its solutions.
        setResult({ ...data.last_result, next_lesson: data.next_lesson, stuck: data.stuck });
        setAttemptNumber(Math.max(done, 1));
      } else {
        setAttemptNumber(done + 1);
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
      if (result) setAttemptNumber((n) => n + 1);
      setAttempt(response.data.attempt);
      setAnswers({});
      setStep(0);
      setResult(null);
      setWait(null);
      window.scrollTo?.(0, 0);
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

  const lessonPath = `/learn/${courseId}/lessons/${lessonId}`;
  const header = (
    <header className="assignment-head">
      <Link to={lessonPath} className="assignment-head__back">
        ← Back to the lesson
      </Link>
      <h1 className="assignment-head__title">
        Assignment{overview?.lesson?.title ? `: ${overview.lesson.title}` : ''}
      </h1>
      <p className="assignment-head__attempt">Attempt {attemptNumber}</p>
    </header>
  );

  if (!overview && !error)
    return (
      <div style={{ textAlign: 'center', padding: '40px' }} role="status">
        Loading...
      </div>
    );

  if (result) {
    return (
      <div className="assignment-page">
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
      <div className="assignment-page">
        {header}
        <div className="card assignment-card">
          <QuestionStep
            key={question.id}
            question={question}
            index={step}
            total={questions.length}
            value={answers[question.id]}
            onChange={(value) => setAnswers((prev) => ({ ...prev, [question.id]: value }))}
          />
          {last && unanswered > 0 && (
            <p className="assignment-note">
              You have not answered {unanswered} {unanswered === 1 ? 'question' : 'questions'}. An empty answer is
              marked wrong.
            </p>
          )}
          {error && (
            <p role="alert" className="assignment-error">
              {error}
            </p>
          )}
          <div className="assignment-step-buttons">
            <Button variant="secondary" onClick={() => setStep((s) => s - 1)} disabled={step === 0}>
              Back
            </Button>
            {last ? (
              <Button onClick={handIn} disabled={busy} data-testid="hand-in">
                {busy ? 'Marking…' : 'Hand in'}
              </Button>
            ) : (
              <Button onClick={() => setStep((s) => s + 1)} data-testid="next-question">
                Next question
              </Button>
            )}
          </div>
        </div>
        <div className="assignment-help">
          <AskTutorButton key={question.id} context={{ lessonId, questionId: question.id, mode: 'assignment' }} />
          <ReportProblem
            key={`report-${question.id}`}
            itemType="lesson"
            itemId={lessonId}
            note={`Assignment question ${question.id}:`}
          />
        </div>
      </div>
    );
  }

  const blocked = overview?.blocked;
  return (
    <div className="assignment-page">
      {header}
      <div className="card assignment-card">
        {error && (
          <p role="alert" className="assignment-error">
            <TriangleAlertIcon className="icon-inline" size="1em" aria-hidden="true" /> {error}
          </p>
        )}
        {overview && (
          <>
            <p style={{ marginTop: 0 }}>
              {overview.questions_per_attempt} questions, one at a time. Get {overview.pass_mark}% or more to open the
              next lesson.
            </p>
            {overview.passed && <p className="assignment-note">You passed this already. This try is for practice.</p>}
            {overview.test_out && (
              <p className="assignment-note">
                You can take this before you watch the lesson. If you pass, the lesson counts as done.
              </p>
            )}
            {wait && <WaitNotice wait={wait} onOver={() => setWait(null)} />}
            {blocked && blocked.code !== 'wait' && <p className="assignment-note">{blocked.message}</p>}
            <div className="assignment-actions">
              <Button
                onClick={start}
                disabled={busy || Boolean(wait) || (blocked && blocked.code !== 'wait')}
                data-testid="begin-assignment"
              >
                Start
              </Button>
              {wait && (
                <Link to={lessonPath} className="btn btn-secondary">
                  Go back to the lesson
                </Link>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
};

export default AssignmentView;
