import React, { useEffect, useState } from 'react';
import { useNavigate, useParams, Link } from 'react-router-dom';
import api from '../../services/api';
import { BookOpenIcon, CircleCheck, Lock, TriangleAlertIcon } from 'lucide-react';
import { useLanguage } from '../../contexts/LanguageContext';
import { LessonIcon } from '../../components/ui/icons';
import Button from '../../components/ui/Button';
import { lessonStatusLabel, passCountText, statusBadgeStyle } from './lessonStatus';
import { levelShort } from '../../utils/schoolLevels';

const CourseDetail = () => {
  const { t } = useLanguage();
  const { courseId } = useParams();
  const navigate = useNavigate();
  const [course, setCourse] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [enrolling, setEnrolling] = useState(false);

  useEffect(() => {
    fetchCourse();
  }, [courseId]);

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

  if (loading) return <div style={{ textAlign: 'center', padding: '40px' }}>{t('learnLoadingCourse')}</div>;
  if (error || !course) {
    return (
      <div style={{ textAlign: 'center', padding: '40px' }}>
        <p style={{ color: 'red' }}><TriangleAlertIcon className="icon-inline" size="1em" aria-hidden="true" /> {error || t('learnCourseNotFound')}</p>
        <Link to="/learn">{t('learnBackToLearn')}</Link>
      </div>
    );
  }

  const total = course.lessons.length;
  // Only a passed assignment counts. Lessons done before assignments started
  // stay open but are counted apart, never as passed.
  const openedBefore = course.lessons.filter((l) => l.status === 'passed' && l.opened_before_assignments).length;
  const passedCount = course.lessons.filter((l) => l.status === 'passed').length - openedBefore;
  const progressPct = total ? Math.round((passedCount / total) * 100) : 0;
  const passMark = course.pass_mark ?? 70;
  // The lesson to do now: the first open one not yet passed.
  const current = course.enrolled ? course.lessons.find((l) => l.status && l.status !== 'passed' && l.status !== 'locked') : null;

  return (
    <div style={{ maxWidth: '800px', margin: '0 auto', padding: '20px' }}>
      <Link to="/learn" style={{ color: 'var(--primary)', fontSize: '0.9375rem' }}>{t('learnAllCoursesLink')}</Link>

      <h2 style={{ color: 'var(--primary)', margin: '12px 0 4px 0' }}>{course.title}</h2>
      {course.level && (
        <span style={{ background: 'var(--primary-bg)', padding: '2px 10px', borderRadius: '12px', fontSize: '0.875rem' }}>
          {levelShort(course.level, course.country)}
        </span>
      )}
      <p style={{ color: 'var(--text-muted)', margin: '16px 0' }}>{course.description}</p>

      {course.enrolled ? (
        <div style={{ marginBottom: '20px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '4px 12px', fontSize: '0.9375rem', color: 'var(--text-muted)', marginBottom: '4px' }}>
            <span>{t('learnYourProgress')}</span>
            <span data-testid="course-pass-count">{passCountText(passedCount, total, openedBefore)} · pass mark {passMark}%</span>
          </div>
          <div style={{ height: '6px', background: 'var(--surface-sunken)', borderRadius: '3px' }} role="progressbar" aria-label={`${passedCount} of ${total} lessons passed`} aria-valuenow={progressPct} aria-valuemin={0} aria-valuemax={100}>
            <div style={{ width: `${progressPct}%`, height: '100%', background: 'var(--primary)', borderRadius: '3px', transition: 'width 0.4s ease' }} />
          </div>
        </div>
      ) : (
        <Button onClick={handleEnroll} disabled={enrolling} style={{ marginBottom: '20px' }}>
          {!enrolling && <BookOpenIcon className="icon-inline" size="1em" aria-hidden="true" />}{enrolling ? t('learnEnrolling') : t('learnEnrollInCourse')}
        </Button>
      )}

      <h3 style={{ color: 'var(--text)' }}>{t('learnCurriculum')}</h3>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
        {course.lessons.map((lesson) => {
          // Not enrolled: only free previews open. Enrolled: a lesson opens
          // once the one before it is passed (the server decides).
          const notEnrolled = !course.enrolled && !lesson.is_free_preview;
          const gated = lesson.status === 'locked';
          const locked = notEnrolled || gated;
          const label = course.enrolled ? lessonStatusLabel(lesson) : null;
          const isCurrent = current?.id === lesson.id;
          const counted = lesson.status === 'passed' && !lesson.opened_before_assignments;
          const open = () => !locked && navigate(`/learn/${courseId}/lessons/${lesson.id}`);
          return (
            <div
              key={lesson.id}
              role={locked ? undefined : 'link'}
              tabIndex={locked ? undefined : 0}
              aria-disabled={locked || undefined}
              aria-current={isCurrent ? 'step' : undefined}
              className={isCurrent ? 'is-current-row' : undefined}
              data-testid={`lesson-row-${lesson.id}`}
              onClick={open}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  open();
                }
              }}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '12px',
                padding: '14px 16px',
                border: isCurrent ? '2px solid var(--primary)' : '1px solid var(--border)',
                borderRadius: '8px',
                background: locked ? 'var(--surface-muted)' : isCurrent ? 'var(--primary-bg)' : 'white',
                cursor: locked ? 'not-allowed' : 'pointer',
                opacity: notEnrolled ? 0.6 : 1,
              }}
            >
              <span style={{ display: 'inline-flex' }}>
                {counted || (!lesson.status && lesson.watched) ? (
                  <CircleCheck size={20} color="var(--success)" aria-label={t('learnWatched')} />
                ) : (
                  <LessonIcon type={lesson.lesson_type} size={20} color="var(--primary)" />
                )}
              </span>
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontWeight: 500 }}>{lesson.title}</div>
                <div style={{ fontSize: '0.875rem', color: 'var(--gray-500)' }}>
                  {lesson.duration_minutes ? t('learnMinutes').replace('{count}', lesson.duration_minutes) : ''}
                  {lesson.is_free_preview && ` ${t('learnFreePreview')}`}
                  {lesson.is_draft && ' · Draft: not yet checked by a teacher'}
                </div>
                {course.enrolled && gated && (
                  <div style={{ fontSize: '0.875rem', color: 'var(--text-muted)', marginTop: '2px' }}>
                    {lesson.blocked_by ? <>Pass the assignment for <em>{lesson.blocked_by.title}</em> to open this.</> : lesson.locked_message}
                  </div>
                )}
              </div>
              {label && <span style={statusBadgeStyle(lesson.status, lesson)}>{label}</span>}
              {locked && <Lock size={18} color="var(--text-subtle)" aria-label="Locked" />}
            </div>
          );
        })}
      </div>
      {course.enrolled && (
        <p style={{ fontSize: '0.875rem', color: 'var(--text-muted)', marginTop: '16px' }}>
          Lessons open one at a time. Score {passMark}% or more on a lesson&apos;s assignment to open the next one.
        </p>
      )}
    </div>
  );
};

export default CourseDetail;
