// Where a pupil stands with a lesson. The server decides the status
// (backend/modules/assignments/service.py); this only words it.
// Pupil copy: short and plain, for a 12-year-old reading English as a
// second language.

export const passedLabel = (lesson) =>
  lesson.grandfathered || lesson.best_score === null || lesson.best_score === undefined ? 'Done' : `${lesson.best_score}%`;

export const lessonStatusLabel = (lesson) => {
  switch (lesson?.status) {
    case 'locked':
      return 'Locked';
    case 'passed':
      // Done before assignments started: open, but not tested.
      return lesson.opened_before_assignments ? 'Opened before assignments' : `Passed · ${passedLabel(lesson)}`;
    case 'assignment_due':
      return 'Assignment due';
    case 'unlocked':
      return 'Unlocked by teacher';
    case 'open':
      return lesson.no_assignment ? 'Open · No assignment yet' : 'Open';
    default:
      return null;
  }
};

// The badge colours for a status. Colour is never the only signal: every
// status also has its words.
export const lessonStatusTone = (status, lesson) => {
  if (status === 'passed' && lesson?.opened_before_assignments) return { background: 'var(--surface-muted)', color: 'var(--text)' };
  if (status === 'passed') return { background: 'var(--primary-bg)', color: 'var(--primary)' };
  if (status === 'assignment_due') return { background: 'var(--warning-bg)', color: 'var(--text)' };
  if (status === 'locked') return { background: 'var(--surface-sunken)', color: 'var(--text-muted)' };
  return { background: 'var(--surface-muted)', color: 'var(--text)' };
};

export const statusBadgeStyle = (status, lesson) => ({
  display: 'inline-block',
  fontSize: '0.8125rem',
  fontWeight: 600,
  padding: '2px 8px',
  borderRadius: '999px',
  border: '1px solid var(--border)',
  whiteSpace: 'nowrap',
  ...lessonStatusTone(status, lesson),
});

const TYPE_NAMES = { video: 'Video', text: 'Reading', quiz: 'Quiz' };

export const lessonMeta = (lesson) =>
  [TYPE_NAMES[lesson.lesson_type] || 'Lesson', lesson.duration_minutes ? `${lesson.duration_minutes} min` : null].filter(Boolean).join(' · ');

// About how much mobile data a video lesson uses: 4 MB a minute, rounded to
// the nearest 5. It is an estimate, so the page says "about".
export const dataEstimateMb = (minutes) => (minutes ? Math.max(5, Math.round((minutes * 4) / 5) * 5) : null);

// "4 of 9 lessons passed · 1 opened before assignments": lessons done before
// assignments started stay open but are never counted as passed.
export const passCountText = (passed, total, openedBefore, noun = 'lessons passed') =>
  `${passed} of ${total} ${noun}${openedBefore ? ` · ${openedBefore} opened before assignments` : ''}`;
