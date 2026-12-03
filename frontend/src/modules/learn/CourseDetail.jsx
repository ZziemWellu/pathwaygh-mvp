import React, { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { ArrowLeft, Check, Lock } from 'lucide-react';
import api from '../../services/api';
import { useLanguage } from '../../contexts/LanguageContext';
import Button from '../../components/ui/Button';
import { lessonMeta, lessonStatusLabel, lessonStatusTone, passCountText, passedLabel } from './lessonStatus';

const LessonStatus = ({ lesson }) => {
  if (lesson.status === 'passed' && lesson.opened_before_assignments) {
    return <span className="muted">Opened before assignments</span>;
  }
  if (lesson.status === 'passed') {
    return (
      <span className="text-action strong">
        <Check size={16} className="icon-inline" aria-hidden="true" /> <span className="visually-hidden">Passed, </span>{passedLabel(lesson)}
      </span>
    );
  }
  if (lesson.status === 'locked') {
    return (
      <span className="locked-text">
        <Lock size={16} className="icon-inline" aria-hidden="true" /> Locked
      </span>
    );
  }
  const label = lessonStatusLabel(lesson);
  return label ? <span className={lessonStatusTone(lesson.status, lesson)}>{label}</span> : null;
};

const CourseDetail = () => {
  const { t } = useLanguage();
  const { courseId } = useParams();
  const [course, setCourse] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [enrolling, setEnrolling] = useState(false);
  const [lockedOpen, setLockedOpen] = useState(null);

  const fetchCourse = async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await api.get(`/api/learn/courses/${courseId}`);
      setCourse(response.data);
    } catch (err) {
      console.error('Course detail error:', err);
      setError(err.response?.status === 404 ? t('learnCourseNotFound') : t('learnFailedToLoadCourse'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCourse();
  }, [courseId]);

  const handleEnroll = async () => {
    setEnrolling(true);
    try {
      await api.post(`/api/learn/courses/${courseId}/enroll`);
      await fetchCourse();
    } catch (err) {
      console.error('Enrollment error:', err);
      setError(t('learnFailedToEnroll'));
    } finally {
      setEnrolling(false);
    }
  };

  if (loading) return <div className="loading" role="status">{t('learnLoadingCourse')}</div>;
  if (error || !course) {
    return (
      <div className="page">
        <p role="alert" className="error-text">{error || t('learnCourseNotFound')}</p>
        <Link to="/learn">{t('learnBackToLearn')}</Link>
      </div>
    );
  }

  const total = course.lessons.length;
  // Lessons done before assignments started stay open but aren't counted.
  const openedBefore = course.lessons.filter((l) => l.status === 'passed' && l.opened_before_assignments).length;
  const passed = course.lessons.filter((l) => l.status === 'passed').length - openedBefore;
  const pct = total ? Math.round((passed / total) * 100) : 0;
  const passMark = course.pass_mark ?? 70;
  // The lesson to do now: the first open one not yet passed.
  const current = course.enrolled ? course.lessons.find((l) => l.status && l.status !== 'passed' && l.status !== 'locked') : null;

  return (
    <div className="page">
      <Link to="/learn" className="back-link" aria-label="All courses">
        <ArrowLeft size={20} aria-hidden="true" /> <span className="small">Courses</span>
      </Link>
      <h1 style={{ marginTop: '4px' }}>{course.title}</h1>

      {course.enrolled ? (
        <div style={{ margin: '8px 0 20px' }}>
          <p className="muted" data-testid="course-pass-count">{passCountText(passed, total, openedBefore)} · pass mark {passMark}%</p>
          <div className="bar" style={{ marginTop: '8px' }} role="progressbar" aria-label={`${passed} of ${total} lessons passed`} aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
            <div className="bar__fill" style={{ width: `${pct}%` }} />
          </div>
        </div>
      ) : (
        <div style={{ margin: '8px 0 20px' }}>
          {course.description && <p className="muted">{course.description}</p>}
          <div className="button-row">
            <Button onClick={handleEnroll} disabled={enrolling}>
              {enrolling ? t('learnEnrolling') : t('learnEnrollInCourse')}
            </Button>
          </div>
        </div>
      )}

      <ol className="rows course-lessons">
        {course.lessons.map((lesson, index) => {
          // Not enrolled: only free previews open. Enrolled: a lesson opens
          // once the one before it is passed (the server decides).
          const notEnrolled = !course.enrolled && !lesson.is_free_preview;
          const locked = notEnrolled || lesson.status === 'locked';
          const isCurrent = current?.id === lesson.id;
          const dotClass = lesson.status === 'passed' ? 'dot--passed' : locked ? 'dot--locked' : isCurrent ? 'dot--current' : '';
          const showingMessage = lockedOpen === lesson.id;
          const body = (
            <>
              <span className={`dot ${dotClass}`} aria-hidden="true">{index + 1}</span>
              <span className="row__main">
                <span className="row__title">{lesson.title}</span>
                <span className="row__meta">
                  {lessonMeta(lesson)}
                  {lesson.is_free_preview && !course.enrolled && ' · Free preview'}
                  {lesson.is_draft && ' · Draft'}
                </span>
              </span>
              <span className="row__end">
                {course.enrolled ? <LessonStatus lesson={lesson} /> : locked ? <LessonStatus lesson={{ status: 'locked' }} /> : null}
              </span>
            </>
          );
          return (
            <li key={lesson.id} className={isCurrent ? 'is-current-row' : undefined} data-testid={`lesson-row-${lesson.id}`}>
              {locked ? (
                <>
                  <button
                    type="button"
                    className="row__link course-lessons__row"
                    aria-expanded={showingMessage}
                    aria-controls={`locked-${lesson.id}`}
                    onClick={() => setLockedOpen(showingMessage ? null : lesson.id)}
                  >
                    <span className="visually-hidden">Lesson {index + 1}: </span>
                    {body}
                  </button>
                  {showingMessage && (
                    <p id={`locked-${lesson.id}`} className="course-lessons__locked" role="status">
                      {notEnrolled ? 'Start the course to open this lesson.' : lesson.locked_message || 'Pass the lesson before to open this.'}
                    </p>
                  )}
                </>
              ) : (
                <Link
                  to={`/learn/${courseId}/lessons/${lesson.id}`}
                  className="row__link course-lessons__row"
                  aria-current={isCurrent ? 'step' : undefined}
                >
                  <span className="visually-hidden">Lesson {index + 1}: </span>
                  {body}
                </Link>
              )}
            </li>
          );
        })}
      </ol>
      <p className="subtle small" style={{ marginTop: '16px' }}>
        Lessons open one at a time. Score {passMark}% or more on a lesson&apos;s assignment to open the next one.
      </p>
    </div>
  );
};

export default CourseDetail;
