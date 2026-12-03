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
      return `Passed · ${passedLabel(lesson)}`;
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

// The colour class for a status. Colour is never the only signal: every
// status also has its words, and passed and not passed have an icon.
export const lessonStatusTone = (status) => {
  if (status === 'passed') return 'text-action';
  if (status === 'assignment_due') return 'text-not-passed';
  if (status === 'locked') return 'locked-text';
  return 'muted';
};

const TYPE_NAMES = { video: 'Video', text: 'Reading', quiz: 'Quiz' };

export const lessonMeta = (lesson) =>
  [TYPE_NAMES[lesson.lesson_type] || 'Lesson', lesson.duration_minutes ? `${lesson.duration_minutes} min` : null].filter(Boolean).join(' · ');

// About how much mobile data a video lesson uses: 4 MB a minute, rounded to
// the nearest 5. It is an estimate, so the page says "about".
export const dataEstimateMb = (minutes) => (minutes ? Math.max(5, Math.round((minutes * 4) / 5) * 5) : null);
