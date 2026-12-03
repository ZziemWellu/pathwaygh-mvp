import React, { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import ReactMarkdown from 'react-markdown';
import { ArrowLeft, Check, Lock } from 'lucide-react';
import api from '../../services/api';
import ExerciseSection from './ExerciseSection';
import VideoPoster from './VideoPoster';
import { useLanguage } from '../../contexts/LanguageContext';
import { useGamificationNotify } from '../../contexts/GamificationNotifyContext';
import Button from '../../components/ui/Button';
import ReportProblem from '../../components/common/ReportProblem';
import AskTutorButton from '../../components/ai/AskTutorButton';
import { getToken } from '../../constants/auth';
import { dataEstimateMb } from './lessonStatus';

// The lesson's assignment, at the foot of the page: start it (or carry on
// with it), then move on once it is passed. The server says where the pupil
// stands; nothing here decides it.
const LessonFooter = ({ courseId, lessonId, watched, tutorContext }) => {
  const [info, setInfo] = useState(null);

  useEffect(() => {
    if (!getToken()) return undefined;
    let cancelled = false;
    api
      .get(`/api/learn/lessons/${lessonId}/assignment`)
      .then((response) => !cancelled && setInfo(response.data))
      .catch(() => !cancelled && setInfo(null));
    return () => {
      cancelled = true;
    };
  }, [lessonId, watched]);

  const assignmentPath = `/learn/${courseId}/lessons/${lessonId}/assignment`;
  const hint = <AskTutorButton context={tutorContext} block />;

  if (!info || info.no_assignment) {
    return (
      <div className="sticky-footer" data-testid="assignment-card">
        {info?.no_assignment && <p className="muted small">No assignment for this lesson yet.</p>}
        {hint}
      </div>
    );
  }

  const resumable = Boolean(info.in_progress);
  const needsWatching = info.blocked?.code === 'not_watched' && !resumable && !info.passed;
  const count = info.questions_per_attempt;
  const next = info.next_lesson;
  // Done before assignments started: it stays open, but isn't counted as
  // passed. The assignment is optional and counts the lesson.
  const optional = Boolean(info.opened_before_assignments);
  const againLabel = optional ? 'Take the assignment' : 'Do the assignment again';

  let primary;
  if (info.passed && next?.open) {
    primary = <Link to={`/learn/${courseId}/lessons/${next.id}`} className="btn btn-primary btn-block" data-testid="next-lesson-link">Next lesson</Link>;
  } else if (resumable) {
    primary = <Link to={assignmentPath} className="btn btn-primary btn-block" data-testid="start-assignment">Continue assignment</Link>;
  } else if (needsWatching) {
    primary = <Button block disabled data-testid="start-assignment">Start assignment · {count} questions</Button>;
  } else {
    primary = (
      <Link to={assignmentPath} className="btn btn-primary btn-block" data-testid="start-assignment">
        {info.passed ? againLabel : `Start assignment · ${count} questions`}
      </Link>
    );
  }

  return (
    <div className="sticky-footer" data-testid="assignment-card">
      {optional ? (
        <p className="muted small" data-testid="optional-assignment">Take the assignment to count this lesson.</p>
      ) : info.passed ? (
        <p className="text-action small strong"><Check size={16} className="icon-inline" aria-hidden="true" /> You passed this lesson{info.best_score !== null && info.best_score !== undefined ? ` · best score ${info.best_score}%` : ''}</p>
      ) : needsWatching ? (
        <p className="muted small">{info.blocked.message}</p>
      ) : info.test_out ? (
        <p className="muted small">You can take the assignment before you watch. If you pass, the lesson counts as done.</p>
      ) : info.attempts > 0 ? (
        <p className="text-not-passed small">Not passed yet · best score {info.best_score ?? 0}% · you need {info.pass_mark}%</p>
      ) : null}
      {info.stuck && !info.passed && <p className="muted small">Your teacher can see this is hard for you and can help.</p>}
      {primary}
      {info.passed && next?.open && (
        <Link to={assignmentPath} className="btn btn-secondary btn-block">{againLabel}</Link>
      )}
      {hint}
    </div>
  );
};

const LessonView = () => {
  const { t } = useLanguage();
  const { notify } = useGamificationNotify();
  const { courseId, lessonId } = useParams();
  const [lesson, setLesson] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [marking, setMarking] = useState(false);
  const [justCompleted, setJustCompleted] = useState(null);
  const [locked, setLocked] = useState(null);

  const fetchLesson = async () => {
    setLoading(true);
    setError(null);
    setLocked(null);
    try {
      const response = await api.get(`/api/learn/lessons/${lessonId}`);
      setLesson(response.data);
      // Going back to a lesson counts: from the 4th failed assignment it
      // lets the pupil try again without waiting.
      if (getToken()) api.post(`/api/learn/lessons/${lessonId}/opened`).catch(() => {});
    } catch (err) {
      const detail = err.response?.data?.detail;
      if (err.response?.status === 403 && detail?.code === 'lesson_locked') {
        setLocked(detail.message);
      } else {
        console.error('Lesson error:', err);
        setError(err.response?.status === 404 ? t('learnLessonNotFound') : t('learnFailedToLoadLesson'));
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLesson();
  }, [lessonId]);

  const markWatched = async () => {
    setMarking(true);
    try {
      const response = await api.post(`/api/learn/lessons/${lessonId}/progress`, { watched: true });
      setLesson((prev) => ({ ...prev, watched: true }));
      notify(response.data.gamification);
      if (response.data.course_completed) setJustCompleted(true);
    } catch (err) {
      console.error('Progress update error:', err);
    } finally {
      setMarking(false);
    }
  };

  const back = (
    <Link to={`/learn/${courseId}`} className="back-link" aria-label={t('learnBackToCourse')}>
      <ArrowLeft size={20} aria-hidden="true" /> <span className="small">Course</span>
    </Link>
  );

  if (loading) return <div className="loading" role="status">{t('learnLoadingLesson')}</div>;
  if (locked) {
    return (
      <div className="page" data-testid="lesson-locked">
        {back}
        <h1 style={{ marginTop: '4px' }}><Lock size={22} className="icon-inline" aria-hidden="true" /> This lesson is locked</h1>
        <p className="muted" style={{ marginTop: '8px' }}>{locked}</p>
      </div>
    );
  }
  if (error || !lesson) {
    return (
      <div className="page">
        {back}
        <p role="alert" className="error-text">{error || t('learnLessonNotFound')}</p>
      </div>
    );
  }

  const isVideo = lesson.lesson_type === 'video';
  const megabytes = dataEstimateMb(lesson.duration_minutes);
  const tutorContext = { lessonId: lesson.id };

  return (
    <div className="page lesson">
      {back}
      {lesson.lesson_number && <p className="muted small">Lesson {lesson.lesson_number} of {lesson.lessons_total}</p>}
      <h1 className="lesson__title">{lesson.title}</h1>

      {lesson.is_draft && (
        <p role="note" className="note">A teacher hasn&apos;t checked this yet. If something looks wrong, ask your teacher or report it below.</p>
      )}

      {isVideo && (
        <section aria-label="Video" className="lesson__video">
          {lesson.video_url ? (
            <>
              <VideoPoster url={lesson.video_url} title={lesson.title} onEnded={markWatched} />
              <p className="lesson__video-meta">
                <span className="strong">Watch the video{lesson.duration_minutes ? ` · ${lesson.duration_minutes} min` : ''}</span>
                {megabytes && <span className="muted small">uses at least about {megabytes} MB of data</span>}
              </p>
              {megabytes && <p className="muted small">To save data, choose 144p in the video&apos;s settings.</p>}
            </>
          ) : (
            <p className="note">{t('learnVideoComingSoon')}</p>
          )}
        </section>
      )}

      {lesson.content ? (
        <section aria-labelledby="lesson-idea" className="lesson__content">
          <h2 id="lesson-idea" className="section-title">The idea</h2>
          <ReactMarkdown>{lesson.content}</ReactMarkdown>
        </section>
      ) : lesson.lesson_type === 'text' ? (
        <p className="note">{t('learnContentComingSoon')}</p>
      ) : lesson.lesson_type === 'quiz' ? (
        <p className="note">
          {t('learnPracticeQuizLesson')} <Link to="/practice">{t('learnGoToPractice')}</Link>
        </p>
      ) : null}

      {lesson.description && <p className="muted" style={{ marginTop: '16px' }}>{lesson.description}</p>}
      {lesson.attribution && <p className="subtle small" style={{ marginTop: '8px' }}>Adapted from: {lesson.attribution}</p>}

      <div style={{ marginTop: '20px' }}>
        {lesson.watched ? (
          <p className="text-action strong" data-testid="lesson-done">
            {isVideo ? 'You watched this lesson' : 'You read this lesson'} <Check size={18} className="icon-inline" aria-hidden="true" />
          </p>
        ) : (
          <Button variant="secondary" onClick={markWatched} disabled={marking}>
            {marking ? t('learnMarking') : isVideo ? t('learnMarkAsWatched') : t('learnMarkAsRead')}
          </Button>
        )}
      </div>

      {justCompleted && <p className="note" role="status">{t('learnCourseCompleteBanner')}</p>}

      {lesson.has_exercises && <ExerciseSection lessonId={lessonId} exercises={lesson.exercises} bestScore={lesson.best_score} />}

      <div style={{ marginTop: '16px' }}>
        <ReportProblem key={lesson.id} itemType="lesson" itemId={lesson.id} />
      </div>

      {lesson.status && getToken() ? (
        <LessonFooter courseId={courseId} lessonId={lessonId} watched={lesson.watched} tutorContext={tutorContext} />
      ) : (
        <div className="sticky-footer">
          <AskTutorButton context={tutorContext} block />
        </div>
      )}
    </div>
  );
};

export default LessonView;
