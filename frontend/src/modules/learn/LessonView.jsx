import React, { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import ReactMarkdown from 'react-markdown';
import api from '../../services/api';
import ExerciseSection from './ExerciseSection';
import { useLanguage } from '../../contexts/LanguageContext';
import { useGamificationNotify } from '../../contexts/GamificationNotifyContext';
import { CircleCheckIcon, CirclePlayIcon, FileTextIcon, LockIcon, PartyPopperIcon, TriangleAlertIcon } from 'lucide-react';
import Button from '../../components/ui/Button';
import ReportProblem from '../../components/common/ReportProblem';
import AskTutorButton from '../../components/ai/AskTutorButton';
import { getToken } from '../../constants/auth';
import AssignmentCard from './AssignmentCard';
import VideoPoster from './VideoPoster';
import { dataEstimateMb } from './lessonStatus';
import './Learn.css';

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

  useEffect(() => {
    fetchLesson();
  }, [lessonId]);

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

  const markWatched = async () => {
    setMarking(true);
    try {
      const response = await api.post(`/api/learn/lessons/${lessonId}/progress`, { watched: true });
      setLesson((prev) => ({ ...prev, watched: true }));
      notify(response.data.gamification);
      if (response.data.course_completed) {
        setJustCompleted(true);
      }
    } catch (err) {
      console.error('Progress update error:', err);
    } finally {
      setMarking(false);
    }
  };

  if (loading) return <div style={{ textAlign: 'center', padding: '40px' }}>{t('learnLoadingLesson')}</div>;
  if (locked) {
    return (
      <div style={{ textAlign: 'center', padding: '40px' }} data-testid="lesson-locked">
        <p style={{ fontWeight: 'bold' }}><LockIcon className="icon-inline" size="1em" aria-hidden="true" /> This lesson is locked.</p>
        <p>{locked}</p>
        <Link to={`/learn/${courseId}`}>{t('learnBackToCourse')}</Link>
      </div>
    );
  }
  if (error || !lesson) {
    return (
      <div style={{ textAlign: 'center', padding: '40px' }}>
        <p style={{ color: 'red' }}><TriangleAlertIcon className="icon-inline" size="1em" aria-hidden="true" /> {error || t('learnLessonNotFound')}</p>
        <Link to={`/learn/${courseId}`}>{t('learnBackToCourse')}</Link>
      </div>
    );
  }

  const hasPlayableVideo = lesson.lesson_type === 'video' && lesson.video_url;
  // About how much data the video uses; the player loads only on tap.
  const megabytes = dataEstimateMb(lesson.duration_minutes);

  return (
    <div style={{ maxWidth: '800px', margin: '0 auto', padding: '20px' }}>
      <Link to={`/learn/${courseId}`} style={{ color: 'var(--primary)', fontSize: '0.9375rem' }}>{t('learnBackToCourse')}</Link>

      {lesson.lesson_number && (
        <p style={{ margin: '12px 0 0 0', fontSize: '0.875rem', color: 'var(--text-muted)' }}>Lesson {lesson.lesson_number} of {lesson.lessons_total}</p>
      )}
      <h2 style={{ color: 'var(--primary)', margin: lesson.lesson_number ? '2px 0 16px 0' : '12px 0 16px 0' }}>{lesson.title}</h2>

      {lesson.is_draft && (
        <p role="note" style={{ margin: '0 0 16px 0', padding: '10px 14px', background: 'var(--warning-bg)', borderRadius: '8px', fontSize: '0.9375rem' }}>
          <TriangleAlertIcon className="icon-inline" size="1em" aria-hidden="true" /> A teacher hasn&apos;t checked this yet. If something looks wrong, ask your teacher or report it below.
        </p>
      )}

      {lesson.lesson_type === 'video' ? (
        hasPlayableVideo ? (
          <section aria-label="Video">
            <VideoPoster url={lesson.video_url} title={lesson.title} onEnded={markWatched} />
            <p className="lesson-video-meta">
              <strong>Watch the video{lesson.duration_minutes ? ` · ${lesson.duration_minutes} min` : ''}</strong>
              {megabytes && <span>uses at least about {megabytes} MB of data</span>}
            </p>
            {megabytes && <p className="lesson-data-tip">To save data, choose 144p in the video&apos;s settings.</p>}
          </section>
        ) : (
          <div style={{ padding: '60px 20px', textAlign: 'center', background: 'var(--surface-muted)', borderRadius: '12px', color: 'var(--gray-500)' }}>
            <CirclePlayIcon className="icon-inline" size="1em" aria-hidden="true" /> {t('learnVideoComingSoon')}
          </div>
        )
      ) : lesson.lesson_type === 'text' ? (
        <div className="card" style={{ padding: '24px', lineHeight: 1.7 }}>
          <ReactMarkdown>{lesson.content || t('learnContentComingSoon')}</ReactMarkdown>
        </div>
      ) : (
        <div style={{ padding: '40px 20px', textAlign: 'center', background: 'var(--warning-bg)', borderRadius: '12px' }}>
          <p style={{ margin: 0, color: 'var(--warning)' }}><FileTextIcon className="icon-inline" size="1em" aria-hidden="true" /> {t('learnPracticeQuizLesson')}</p>
          <Link to="/practice" style={{ display: 'inline-block', marginTop: '12px', color: 'var(--primary)', fontWeight: 'bold' }}>
            {t('learnGoToPractice')}
          </Link>
        </div>
      )}

      {lesson.lesson_type === 'video' && lesson.content && (
        <div className="card" style={{ padding: '24px', lineHeight: 1.7, marginTop: '16px' }}>
          <ReactMarkdown>{lesson.content}</ReactMarkdown>
        </div>
      )}

      {lesson.description && <p style={{ color: 'var(--text-muted)', margin: '16px 0' }}>{lesson.description}</p>}

      {lesson.attribution && (
        <p style={{ color: 'var(--text-subtle)', fontSize: '0.875rem', margin: '8px 0' }}>Adapted from: {lesson.attribution}</p>
      )}

      <div style={{ marginTop: '20px', display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '12px' }}>
        {lesson.watched ? (
          <span style={{ color: 'var(--primary)', fontWeight: 'bold' }} data-testid="lesson-done"><CircleCheckIcon className="icon-inline" size="1em" aria-hidden="true" /> {lesson.lesson_type === 'text' ? t('learnCompleted') : t('learnWatched')}</span>
        ) : (
          <Button onClick={markWatched} disabled={marking}>
            {marking ? t('learnMarking') : lesson.lesson_type === 'text' ? t('learnMarkAsRead') : t('learnMarkAsWatched')}
          </Button>
        )}
        <AskTutorButton context={{ lessonId: lesson.id }} />
      </div>

      {justCompleted && (
        <div style={{ marginTop: '16px', padding: '16px', background: 'var(--primary-bg)', border: '1px solid var(--primary-border)', borderRadius: '12px', textAlign: 'center' }}>
          <p style={{ margin: 0, fontWeight: 'bold', color: 'var(--primary)' }}><PartyPopperIcon className="icon-inline" size="1em" aria-hidden="true" /> {t('learnCourseCompleteBanner')}</p>
        </div>
      )}

      {lesson.status && getToken() && <AssignmentCard courseId={courseId} lessonId={lessonId} watched={lesson.watched} />}

      {lesson.has_exercises && (
        <ExerciseSection lessonId={lessonId} exercises={lesson.exercises} bestScore={lesson.best_score} />
      )}

      <ReportProblem key={lesson.id} itemType="lesson" itemId={lesson.id} />
    </div>
  );
};

export default LessonView;
