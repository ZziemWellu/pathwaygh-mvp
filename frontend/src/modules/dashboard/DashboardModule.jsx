import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ChevronRight, CircleCheck, ClipboardCheck, Clock, PlayCircle, Unlock } from 'lucide-react';
import api from '../../services/api';
import { getUser, setUser as setCachedUser } from '../../constants/auth';
import { passCountText } from '../learn/lessonStatus';

const GRADES = ['Primary 1', 'Primary 2', 'Primary 3', 'Primary 4', 'Primary 5', 'Primary 6', 'JHS 1', 'JHS 2', 'JHS 3', 'SHS 1', 'SHS 2', 'SHS 3', 'University'];

const plural = (count, one, many = `${one}s`) => `${count} ${count === 1 ? one : many}`;

// Where the pupil stands with the lesson they stopped at, in one line.
export const resumeStatus = (step) => {
  if (step.status === 'assignment_due') {
    return step.attempts > 0
      ? { icon: Clock, tone: 'text-not-passed', text: `Assignment not passed yet · best score ${step.best_score ?? 0}%` }
      : { icon: ClipboardCheck, tone: 'muted', text: 'Assignment not started yet' };
  }
  if (step.status === 'unlocked') return { icon: Unlock, tone: 'muted', text: 'Unlocked by your teacher' };
  if (step.has_assignment) return { icon: PlayCircle, tone: 'muted', text: 'Watch the lesson, then do the assignment' };
  return { icon: PlayCircle, tone: 'muted', text: 'No assignment for this lesson yet' };
};

// One plain sentence from real counts. Nothing is made up.
export const weekSentence = (week) => {
  if (!week) return null;
  const { assignments_passed: passed, practice_questions: answered } = week;
  if (!passed && !answered) return 'Nothing yet this week. Pass one assignment to get going.';
  const parts = [];
  if (passed) parts.push(`passed ${plural(passed, 'assignment')}`);
  if (answered) parts.push(`answered ${plural(answered, 'practice question')}`);
  return `This week you ${parts.join(' and ')}.`;
};

const LessonBlock = ({ step, label, action }) => {
  const status = step.status ? resumeStatus(step) : null;
  return (
    <section className="frame home-block" aria-labelledby="home-lesson-title">
      <p className="muted small">{step.course_title} · Lesson {step.lesson_number} of {step.lessons_total}</p>
      <h2 id="home-lesson-title" className="home-block__title">{step.lesson_title}</h2>
      {status && (
        <p className={`home-block__status ${status.tone}`}>
          <status.icon size={18} aria-hidden="true" /> {status.text}
        </p>
      )}
      <Link to={`/learn/${step.course_id}/lessons/${step.lesson_id}`} className="btn btn-primary btn-block">
        {action}
      </Link>
      {label && <p className="subtle small">{label}</p>}
    </section>
  );
};

const DashboardModule = () => {
  const navigate = useNavigate();
  const [summary, setSummary] = useState(null);
  const [error, setError] = useState(null);
  const [savingGrade, setSavingGrade] = useState(null);
  const [gradeError, setGradeError] = useState(null);
  const user = getUser();

  const fetchSummary = async () => {
    setError(null);
    try {
      const response = await api.get('/api/dashboard/summary');
      setSummary(response.data);
    } catch (err) {
      console.error('Dashboard error:', err);
      setError('Could not load your page. Check your connection and try again.');
    }
  };

  useEffect(() => {
    fetchSummary();
  }, []);

  const chooseGrade = async (grade) => {
    setSavingGrade(grade);
    setGradeError(null);
    try {
      await api.put('/api/profile/me', { grade });
      // The cached user decides what the nav offers. A failed refresh here
      // only delays that until the next sign-in, so it isn't worth an error.
      api.get('/api/auth/me').then((me) => setCachedUser(me.data.user)).catch(() => {});
      const response = await api.get('/api/dashboard/summary');
      setSummary(response.data);
    } catch (err) {
      setGradeError(err.response?.data?.detail || 'Could not save your class. Please try again.');
    } finally {
      setSavingGrade(null);
    }
  };

  if (error) {
    return (
      <div className="page">
        <h1 className="visually-hidden">Home</h1>
        <p role="alert" className="error-text">{error}</p>
        <button type="button" className="btn btn-secondary" style={{ marginTop: '12px' }} onClick={fetchSummary}>Try again</button>
      </div>
    );
  }

  if (!summary) return <div className="loading" role="status" aria-busy="true">Loading…</div>;

  const { current_courses: courses = [], next_step: step, resume, this_week: week } = summary;
  const firstName = user?.full_name?.split(' ')[0] || 'Hello';

  let lead;
  if (resume) {
    lead = (
      <>
        <p className="muted home-intro">{firstName}, this is where you stopped</p>
        <LessonBlock step={resume} action="Continue lesson" />
      </>
    );
  } else if (step?.kind === 'start') {
    lead = (
      <>
        <p className="muted home-intro">{firstName}, this is a good place to start</p>
        <LessonBlock step={step} action="Start lesson" label={`Picked for ${step.level?.toUpperCase()}.`} />
      </>
    );
  } else if (step?.kind === 'school_admin') {
    lead = (
      <section className="frame home-block" aria-labelledby="home-school">
        <h2 id="home-school" className="home-block__title">Set up your school</h2>
        <p className="muted">Share your join code with pupils, make logins for pupils without email, and see who is stuck.</p>
        <button type="button" className="btn btn-primary btn-block" onClick={() => navigate('/school-admin')}>Open school dashboard</button>
      </section>
    );
  } else if (step?.kind === 'choose_level') {
    lead = (
      <section className="frame home-block" aria-labelledby="home-class">
        <h2 id="home-class" className="home-block__title">Which class are you in?</h2>
        <p className="muted">This picks the right courses and practice for you.</p>
        <div className="home-grades" role="group" aria-label="Choose your class">
          {GRADES.map((grade) => (
            <button key={grade} type="button" className="btn btn-secondary" disabled={!!savingGrade} onClick={() => chooseGrade(grade)}>
              {savingGrade === grade ? 'Saving…' : grade}
            </button>
          ))}
        </div>
        {gradeError && <p className="error-text" role="alert">{gradeError}</p>}
      </section>
    );
  } else {
    lead = (
      <section className="frame home-block" aria-labelledby="home-practice">
        <p className="muted small"><CircleCheck size={16} className="icon-inline text-action" aria-hidden="true" /> No lesson is waiting for you</p>
        <h2 id="home-practice" className="home-block__title">Practise what you know</h2>
        <p className="muted">A quick quiz: 5 questions, about 5 minutes.</p>
        <button type="button" className="btn btn-primary btn-block" onClick={() => navigate('/practice?quick=1')}>Start quick quiz</button>
      </section>
    );
  }

  return (
    <div className="page">
      <h1 className="visually-hidden">Home</h1>
      {lead}

      {summary.stuck_pupils > 0 && (
        <ul className="rows" aria-label="Stuck pupils">
          <li>
            <Link to="/school-admin?view=progress" className="row__link" data-testid="home-stuck">
              <span className="row__main">
                <span className="row__title">
                  {summary.stuck_pupils === 1 ? '1 pupil is stuck.' : `${summary.stuck_pupils} pupils are stuck.`}
                </span>
                <span className="row__meta">See class progress</span>
              </span>
              <ChevronRight size={20} aria-hidden="true" className="subtle" />
            </Link>
          </li>
        </ul>
      )}

      {courses.length > 0 && (
        <section aria-labelledby="home-courses">
          <h2 id="home-courses" className="section-title">Your courses</h2>
          <ul className="rows">
            {courses.map((course) => {
              const passed = course.lessons_passed ?? 0;
              const pct = course.lessons_total ? Math.round((passed / course.lessons_total) * 100) : 0;
              return (
                <li key={course.id}>
                  <Link to={`/learn/${course.id}`} className="row__link">
                    <span className="row__main">
                      <span className="row__title">{course.title}</span>
                      <span className="row__meta">{passCountText(passed, course.lessons_total, course.lessons_opened_before_assignments, 'passed')}</span>
                      <span
                        className="bar"
                        style={{ display: 'block', marginTop: '8px' }}
                        role="progressbar"
                        aria-label={`${course.title}: ${passed} of ${course.lessons_total} lessons passed`}
                        aria-valuenow={pct}
                        aria-valuemin={0}
                        aria-valuemax={100}
                      >
                        <span className="bar__fill" style={{ display: 'block', width: `${pct}%` }} />
                      </span>
                    </span>
                    <ChevronRight size={20} aria-hidden="true" className="subtle" />
                  </Link>
                </li>
              );
            })}
          </ul>
        </section>
      )}

      {week && (
        <section aria-labelledby="home-week">
          <h2 id="home-week" className="section-title">This week</h2>
          <p className="muted">{weekSentence(week)}</p>
        </section>
      )}
    </div>
  );
};

export default DashboardModule;
