import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { RadialBar, RadialBarChart, PolarAngleAxis } from 'recharts';
import {
  ArrowRight, BookOpen, Calculator, CheckCircle2, ChevronRight, ClipboardCheck, Clock, Flame, HelpCircle,
  ListChecks, PencilLine, PlayCircle, Sparkles, Unlock, Users,
} from 'lucide-react';
import api from '../../services/api';
import { getUser, setUser as setCachedUser } from '../../constants/auth';
import GamificationSummary from './GamificationSummary';
import WordOfTheDayCard from './WordOfTheDayCard';
import './DashboardModule.css';
import { formatDate } from '../../utils/date';
import { passCountText } from '../learn/lessonStatus';

const GRADES = ['Primary 1', 'Primary 2', 'Primary 3', 'Primary 4', 'Primary 5', 'Primary 6', 'JHS 1', 'JHS 2', 'JHS 3', 'SHS 1', 'SHS 2', 'SHS 3', 'University'];
const WEEKDAY = ['M', 'T', 'W', 'T', 'F', 'S', 'S'];
const COUNTRY_NAMES = { GH: 'Ghana', NG: 'Nigeria', SL: 'Sierra Leone', LR: 'Liberia', GM: 'The Gambia' };

const lessonMeta = (step) =>
  [step.course_title, `Lesson ${step.lesson_number} of ${step.lessons_total}`, step.duration_minutes && `${step.duration_minutes} min`]
    .filter(Boolean)
    .join(' · ');

const plural = (count, one, many = `${one}s`) => `${count} ${count === 1 ? one : many}`;

// Where the pupil stands with the lesson they stopped at, in one line.
export const resumeStatus = (step) => {
  if (step.status === 'assignment_due') {
    return step.attempts > 0
      ? { icon: Clock, text: `Assignment not passed yet · best score ${step.best_score ?? 0}%` }
      : { icon: ClipboardCheck, text: 'Assignment not started yet' };
  }
  if (step.status === 'unlocked') return { icon: Unlock, text: 'Unlocked by your teacher' };
  if (step.has_assignment) return { icon: PlayCircle, text: 'Watch the lesson, then do the assignment' };
  return { icon: PlayCircle, text: 'No assignment for this lesson yet' };
};

// One plain sentence from real counts. Nothing is made up.
export const nothingThisWeek = (week) => Boolean(week) && !week.assignments_passed && !week.practice_questions;

export const weekSentence = (week) => {
  if (!week) return null;
  const { assignments_passed: passed, practice_questions: answered } = week;
  if (!passed && !answered) return 'Nothing yet this week. Pass one assignment to get going.';
  const parts = [];
  if (passed) parts.push(`passed ${plural(passed, 'assignment')}`);
  if (answered) parts.push(`answered ${plural(answered, 'practice question')}`);
  return `This week you ${parts.join(' and ')}.`;
};

const DashboardModule = () => {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [summary, setSummary] = useState(null);
  const [savingGrade, setSavingGrade] = useState(null);
  const [gradeError, setGradeError] = useState(null);
  const user = getUser();

  useEffect(() => {
    fetchSummary();
  }, []);

  const fetchSummary = async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await api.get('/api/dashboard/summary');
      setSummary(response.data);
    } catch (err) {
      console.error('Dashboard error:', err);
      setError(err.message || 'Failed to load dashboard');
    } finally {
      setLoading(false);
    }
  };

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
      setGradeError(err.response?.data?.detail || 'Could not save your level - please try again.');
    } finally {
      setSavingGrade(null);
    }
  };

  const getGreeting = () => {
    const hour = new Date().getHours();
    if (hour < 12) return 'Good morning';
    if (hour < 17) return 'Good afternoon';
    return 'Good evening';
  };

  if (loading) {
    return (
      <div className="dash" aria-busy="true">
        <div className="dash-skeleton" style={{ height: '64px', marginBottom: '20px' }} />
        <div className="dash-skeleton" style={{ height: '190px', marginBottom: '24px' }} />
        <div className="dash-skeleton" style={{ height: '150px', marginBottom: '20px' }} />
      </div>
    );
  }

  if (error) {
    return (
      <div className="dash" style={{ textAlign: 'center' }}>
        <h2>Home</h2>
        <p style={{ color: 'var(--danger)' }}>{error}</p>
        <button className="dash-btn" onClick={fetchSummary} style={{ margin: '0 auto' }}>Retry</button>
      </div>
    );
  }

  const { overview, current_courses, weak_subjects, weak_topics, recent_activity, next_step: nextStep, resume, this_week: thisWeek, week = [] } = summary;
  // The lesson to go back to: the first open lesson not passed yet, in the
  // course worked in most recently (decided server-side).
  const step = resume ? { ...resume, kind: 'continue' } : nextStep?.kind === 'continue' ? null : nextStep;
  const resumeLine = resume ? resumeStatus(resume) : null;
  // Only lessons whose assignment is passed count. Lessons opened before
  // assignments started are shown apart, never as passed.
  const lessonsPassed = current_courses.reduce((n, c) => n + (c.lessons_passed ?? 0), 0);
  const lessonsTotal = current_courses.reduce((n, c) => n + (c.lessons_total ?? 0), 0);
  const openedBefore = current_courses.reduce((n, c) => n + (c.lessons_opened_before_assignments ?? 0), 0);
  const completionPct = lessonsTotal > 0 ? Math.round((lessonsPassed / lessonsTotal) * 100) : 0;
  const hasCourses = overview.courses_enrolled > 0;
  const activeDays = week.filter((d) => d.active).length;
  // One message only: when nothing has been passed or answered this week the
  // card says so; otherwise it shows the active days and the real counts.
  const nothingYet = nothingThisWeek(thisWeek);
  const weekHeading = nothingYet
    ? 'Nothing yet this week'
    : activeDays > 0
      ? `${activeDays} active day${activeDays === 1 ? '' : 's'} this week`
      : 'Start your streak';
  const firstName = user?.full_name?.split(' ')[0] || 'Student';

  return (
    <div className="dash">
      <header className="dash-greeting">
        <h1>{getGreeting()}, {firstName}</h1>
        <p>{COUNTRY_NAMES[user?.country] || ''}</p>
      </header>

      {/* One clear next action, decided server-side (dashboard/router.py _next_step). */}
      <section className="dash-next" aria-label="Your next step">
        {step?.kind === 'school_admin' ? (
          <>
            <p className="dash-next-eyebrow">Your school</p>
            <h2>Set up your school</h2>
            <p className="dash-next-meta">Share your join code with students, create logins for pupils without email, and follow their progress.</p>
            <button type="button" className="dash-next-cta" onClick={() => navigate('/school-admin')}>
              Open school dashboard <ArrowRight size={18} aria-hidden="true" />
            </button>
          </>
        ) : step?.kind === 'choose_level' ? (
          <>
            <p className="dash-next-eyebrow">Let&apos;s personalise Learning Hotspot</p>
            <h2>Which class are you in?</h2>
            <p className="dash-next-meta">We&apos;ll pick the right courses and practice for you.</p>
            <div className="dash-grade-grid" role="group" aria-label="Choose your class">
              {GRADES.map((grade) => (
                <button key={grade} type="button" className="dash-grade" disabled={!!savingGrade} onClick={() => chooseGrade(grade)}>
                  {savingGrade === grade ? 'Saving…' : grade}
                </button>
              ))}
            </div>
            {gradeError && <p className="dash-next-error" role="alert">{gradeError}</p>}
          </>
        ) : step?.kind === 'continue' || step?.kind === 'start' ? (
          <>
            <p className="dash-next-eyebrow">{step.kind === 'continue' ? 'Continue where you left off' : 'Your next step'}</p>
            <h2>{step.lesson_title}</h2>
            <p className="dash-next-meta">{lessonMeta(step)}</p>
            {resumeLine && (
              <p className="dash-next-status">
                <resumeLine.icon size={16} aria-hidden="true" /> {resumeLine.text}
              </p>
            )}
            <Link to={`/learn/${step.course_id}/lessons/${step.lesson_id}`} className="dash-next-cta">
              <PlayCircle size={18} aria-hidden="true" /> {step.kind === 'continue' ? 'Continue lesson' : 'Start lesson'}
            </Link>
            {step.kind === 'start' && (
              <p className="dash-next-note">
                Picked because you&apos;re in {step.level?.toUpperCase()}.{' '}
                <button type="button" className="dash-next-link" onClick={() => navigate('/learn')}>See all courses</button>
              </p>
            )}
          </>
        ) : (
          <>
            <p className="dash-next-eyebrow">Your next step</p>
            <h2>Keep your skills sharp</h2>
            <p className="dash-next-meta">A 5-question quick quiz across your subjects.</p>
            <button type="button" className="dash-next-cta" onClick={() => navigate('/practice?quick=1')}>
              <PencilLine size={18} aria-hidden="true" /> Start quick quiz
            </button>
          </>
        )}
        <GamificationSummary hideWhenEmpty />
      </section>

      {summary.stuck_pupils > 0 && (
        <ul className="dash-today" aria-label="Stuck pupils" style={{ marginBottom: '24px' }}>
          <li>
            <Link to="/school-admin?view=progress" className="dash-today-row" data-testid="home-stuck">
              <span className="dash-today-icon" style={{ background: 'var(--warning-bg)', color: 'var(--accent-strong)' }}><Users size={22} aria-hidden="true" /></span>
              <span className="dash-today-text">
                <strong>{summary.stuck_pupils === 1 ? '1 pupil is stuck.' : `${summary.stuck_pupils} pupils are stuck.`}</strong>
                <span>See class progress</span>
              </span>
              <ChevronRight size={18} aria-hidden="true" />
            </Link>
          </li>
        </ul>
      )}

      <section aria-labelledby="dash-today">
        <h2 id="dash-today" className="dash-section-title">Today</h2>
        <ul className="dash-today">
          <li>
            <button type="button" className="dash-today-row" onClick={() => navigate('/practice?quick=1')}>
              <span className="dash-today-icon" style={{ background: 'var(--primary-bg)', color: 'var(--primary)' }}><Calculator size={22} aria-hidden="true" /></span>
              <span className="dash-today-text"><strong>Quick quiz</strong><span>5 questions · about 5 minutes</span></span>
              <ChevronRight size={18} aria-hidden="true" />
            </button>
          </li>
        </ul>
      </section>

      <WordOfTheDayCard />

      <section className="dash-card dash-week" aria-labelledby="dash-week">
        <div className="dash-week-head">
          <h2 id="dash-week">{weekHeading}</h2>
          <Flame size={22} color="var(--accent-strong)" aria-hidden="true" />
        </div>
        {thisWeek && (
          <p className="dash-week-sentence">
            {nothingYet ? 'Pass one assignment to get going.' : weekSentence(thisWeek)}
          </p>
        )}
        <p>Finish one lesson or quiz a day to light up the week.</p>
        <ol className="dash-week-days" aria-label="This week">
          {week.map((day, i) => (
            <li key={day.date} className={`${day.active ? 'is-active' : ''} ${day.is_today ? 'is-today' : ''}`}>
              <span aria-hidden="true" />
              {WEEKDAY[i]}
              <span className="visually-hidden">
                {formatDate(day.date)}{day.active ? ', active' : ''}{day.is_today ? ', today' : ''}
              </span>
            </li>
          ))}
        </ol>
      </section>

      {hasCourses && (
        <section style={{ marginTop: '28px' }} aria-labelledby="dash-courses">
          <h2 id="dash-courses" className="dash-section-title"><BookOpen size={17} /> Your courses</h2>
          <div className="dash-card dash-overview" style={{ marginBottom: '14px' }}>
            <div className="dash-ring-wrap">
              <RadialBarChart width={168} height={168} cx={84} cy={84} innerRadius={58} outerRadius={78} barSize={15} data={[{ value: completionPct, fill: 'var(--primary)' }]} startAngle={90} endAngle={-270}>
                <PolarAngleAxis type="number" domain={[0, 100]} angleAxisId={0} tick={false} />
                <RadialBar background={{ fill: 'var(--gray-100)' }} dataKey="value" cornerRadius={8} />
              </RadialBarChart>
              <div className="dash-ring-label">
                <span className="dash-ring-pct">{completionPct}%</span>
                <span className="dash-ring-caption">lessons passed</span>
              </div>
            </div>
            <div className="dash-stats">
              <StatTile icon={BookOpen} label="Courses" value={overview.courses_enrolled} />
              <StatTile icon={ListChecks} label={openedBefore ? `Lessons passed · ${openedBefore} opened before assignments` : 'Lessons passed'} value={`${lessonsPassed}/${lessonsTotal}`} />
              <StatTile icon={PencilLine} label="Quizzes taken" value={overview.quizzes_taken} />
              <StatTile icon={Sparkles} label="Avg quiz score" value={overview.quizzes_taken ? `${overview.average_quiz_score}%` : '—'} />
            </div>
          </div>
          {current_courses.map((c) => {
            const passed = c.lessons_passed ?? 0;
            const pct = c.lessons_total ? Math.round((passed / c.lessons_total) * 100) : 0;
            return (
              <Link key={c.id} to={`/learn/${c.id}`} className={`dash-course-row level-${c.level}`}>
                <div className="dash-course-info">
                  <div className="dash-course-title">{c.title}</div>
                  <div className="dash-course-meta">{passCountText(passed, c.lessons_total, c.lessons_opened_before_assignments, 'passed')}</div>
                  <div
                    className="dash-course-track"
                    role="progressbar"
                    aria-label={`${c.title}: ${passed} of ${c.lessons_total} lessons passed`}
                    aria-valuenow={pct}
                    aria-valuemin={0}
                    aria-valuemax={100}
                  >
                    <div className="dash-course-fill" style={{ width: `${pct}%` }} />
                  </div>
                </div>
                <span className="dash-course-badge">{c.level?.toUpperCase()}</span>
              </Link>
            );
          })}
        </section>
      )}

      {/* Focus areas reflect quiz activity, not enrolment, so a student who has
          only taken practice quizzes still sees them. */}
      {(weak_subjects.length > 0 || (weak_topics && weak_topics.length > 0)) && (
        <div className="dash-card dash-focus" style={{ marginTop: '20px' }}>
          <h2 className="dash-section-title" style={{ color: 'var(--accent-strong)' }}><HelpCircle size={17} /> Focus areas</h2>
          {weak_subjects.length > 0 && (
            <p style={{ margin: 0, color: 'var(--accent-strong)', fontSize: '0.9375rem' }}>
              Your quiz scores are lower in <strong>{weak_subjects.join(', ')}</strong>. Revisit these in Practice to strengthen them.
            </p>
          )}
          {weak_topics && weak_topics.length > 0 && (
            <p style={{ margin: weak_subjects.length > 0 ? '8px 0 0 0' : 0, color: 'var(--accent-strong)', fontSize: '0.9375rem' }}>
              Weakest topics: <strong>{weak_topics.map((t) => `${t.topic_name} (${t.subject_id})`).join(', ')}</strong>
            </p>
          )}
        </div>
      )}

      {hasCourses && recent_activity.length > 0 && (
        <section style={{ marginTop: '28px' }} aria-labelledby="dash-activity">
          <h2 id="dash-activity" className="dash-section-title"><CheckCircle2 size={17} /> Recent activity</h2>
          <div className="dash-timeline">
            {recent_activity.map((item, i) => (
              <div key={i} className="dash-timeline-item">
                <div
                  className="dash-timeline-dot"
                  style={item.type === 'quiz' ? { background: 'var(--accent-bg)', color: 'var(--accent-strong)' } : { background: 'var(--primary-glow)', color: 'var(--primary)' }}
                >
                  {item.type === 'quiz' ? <PencilLine size={16} /> : <CheckCircle2 size={16} />}
                </div>
                <div>
                  <div className="dash-timeline-title">{item.title}</div>
                  <div className="dash-timeline-time">{formatDate(item.time, { fallback: 'Recently' })}</div>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
};

const StatTile = ({ icon: Icon, label, value }) => (
  <div className="dash-stat-tile">
    <div className="dash-stat-icon"><Icon size={17} /></div>
    <div>
      <div className="dash-stat-value">{value}</div>
      <div className="dash-stat-label">{label}</div>
    </div>
  </div>
);

export default DashboardModule;
