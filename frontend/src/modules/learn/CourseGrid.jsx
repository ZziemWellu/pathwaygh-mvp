import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronRight } from 'lucide-react';
import api from '../../services/api';
import { useLanguage } from '../../contexts/LanguageContext';
import Button from '../../components/ui/Button';

// [id, label]: undefined label = t('learnAllCourses'), null = t('learnMyCourses').
// A pupil's list is already narrowed to their level by the server, so level
// filters only show for staff and for older accounts with no level yet.
const LEVEL_FILTERS = [['primary', 'Primary'], ['jhs', 'JHS'], ['shs', 'SHS']];
const filtersFor = (user) => {
  const showLevels = !user?.level || user?.is_admin || user?.is_school_admin;
  return [['all', undefined], ...(showLevels ? LEVEL_FILTERS : []), ['mine', null]];
};

const formatMinutes = (m) => (m >= 60 ? `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ''}` : `${m} min`);

const CourseGrid = ({ user }) => {
  const { t } = useLanguage();
  const [courses, setCourses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  // 'all' | a level | 'mine'; levels filter client-side, 'mine' uses /enrolled.
  const [filter, setFilter] = useState('all');
  const showEnrolledOnly = filter === 'mine';

  const fetchCourses = async () => {
    setLoading(true);
    setError(null);
    try {
      const endpoint = showEnrolledOnly ? '/api/learn/enrolled' : '/api/learn/courses';
      const params = showEnrolledOnly ? {} : { country: user?.country };
      const response = await api.get(endpoint, { params });
      setCourses(Array.isArray(response.data) ? response.data : []);
    } catch (err) {
      console.error('Learn error:', err);
      setError(t('learnFailedToLoadCourses'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCourses();
  }, [showEnrolledOnly, user?.country]);

  const visible = filter === 'all' || filter === 'mine' ? courses : courses.filter((c) => c.level === filter);

  return (
    <div className="page">
      <h1>{t('learnHeading')}</h1>

      <div role="group" aria-label="Filter courses" className="segmented" style={{ margin: '16px 0' }}>
        {filtersFor(user).map(([id, label]) => (
          <button key={id} type="button" aria-pressed={filter === id} className="segmented__item" onClick={() => setFilter(id)}>
            {label === null ? t('learnMyCourses') : label === undefined ? t('learnAllCourses') : label}
          </button>
        ))}
      </div>

      {loading ? (
        <p className="loading" role="status">{t('learnLoadingCourses')}</p>
      ) : error ? (
        <div>
          <p role="alert" className="error-text">{error}</p>
          <Button variant="secondary" onClick={fetchCourses} style={{ marginTop: '12px' }}>{t('retry')}</Button>
        </div>
      ) : visible.length === 0 ? (
        filter === 'mine' ? (
          <div>
            <p className="muted">{t('learnNoEnrolledCourses')}</p>
            <Button variant="secondary" onClick={() => setFilter('all')} style={{ marginTop: '12px' }}>{t('learnBrowseAllCourses')}</Button>
          </div>
        ) : (
          <p className="muted">{t('learnNoCoursesAvailable')}</p>
        )
      ) : (
        <ul className="rows">
          {visible.map((course) => {
            const done = course.lessons_passed ?? course.lessons_completed ?? 0;
            const total = course.lesson_count || 0;
            const pct = total ? Math.round((done / total) * 100) : 0;
            const freeFirst = !course.enrolled && course.lessons_completed === 0 && course.next_lesson?.is_free_preview;
            const meta = [
              course.level && course.level.toUpperCase(),
              t('learnLessonsCount').replace('{count}', total),
              course.duration_minutes && formatMinutes(course.duration_minutes),
              freeFirst && 'first lesson free',
            ].filter(Boolean).join(' · ');
            const resume = course.enrolled && course.next_lesson;
            return (
              <li key={course.id} className="course-row">
                <Link to={`/learn/${course.id}`} className="row__link">
                  <span className="row__main">
                    <span className="row__title">{course.title}</span>
                    <span className="row__meta">{meta}</span>
                    {course.enrolled && (
                      <>
                        <span className="row__meta">{done} of {total} passed</span>
                        <span className="bar" style={{ display: 'block', marginTop: '6px' }} role="progressbar" aria-label={`${course.title} progress`} aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
                          <span className="bar__fill" style={{ display: 'block', width: `${pct}%` }} />
                        </span>
                      </>
                    )}
                  </span>
                  {!resume && <ChevronRight size={20} aria-hidden="true" className="subtle" />}
                </Link>
                {resume && (
                  <Link to={`/learn/${course.id}/lessons/${course.next_lesson.id}`} className="btn btn-secondary btn-sm course-row__continue" aria-label={`Continue ${course.title}`}>
                    Continue
                  </Link>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
};

export default CourseGrid;
