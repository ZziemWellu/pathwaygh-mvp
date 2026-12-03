// Where a pupil stands with a lesson. The server decides the status
// (backend/modules/assignments/service.py); this only words it.
// Pupil copy: short and plain, for a 12-year-old reading English as a
// second language.
export const lessonStatusLabel = (lesson) => {
  switch (lesson?.status) {
    case 'locked':
      return 'Locked';
    case 'passed':
      return lesson.best_score !== null && lesson.best_score !== undefined ? `Passed (${lesson.best_score}%)` : 'Passed';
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

export const lessonStatusTone = (status) => {
  if (status === 'passed') return { background: 'var(--primary-bg)', color: 'var(--primary)' };
  if (status === 'assignment_due') return { background: 'var(--warning-bg)', color: 'var(--text)' };
  if (status === 'locked') return { background: 'var(--surface-sunken)', color: 'var(--text-muted)' };
  return { background: 'var(--surface-muted)', color: 'var(--text)' };
};

export const statusBadgeStyle = (status) => ({
  display: 'inline-block',
  fontSize: '0.8125rem',
  fontWeight: 600,
  padding: '2px 8px',
  borderRadius: '999px',
  border: '1px solid var(--border)',
  whiteSpace: 'nowrap',
  ...lessonStatusTone(status),
});
