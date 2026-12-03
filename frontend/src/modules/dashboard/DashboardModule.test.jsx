import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import DashboardModule from './DashboardModule';
import { GamificationNotifyProvider } from '../../contexts/GamificationNotifyContext';
import api from '../../services/api';

vi.mock('../../services/api', async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, default: { get: vi.fn(), post: vi.fn(), put: vi.fn() } };
});

const week = ['2026-10-26', '2026-10-27', '2026-10-28', '2026-10-29', '2026-10-30', '2026-10-31', '2026-11-01']
  .map((date, i) => ({ date, active: i === 1, is_today: i === 2 }));

const summary = (nextStep, overrides = {}) => ({
  success: true,
  overview: { courses_enrolled: 0, lessons_completed: 0, lessons_total: 0, quizzes_taken: 0, average_quiz_score: 0 },
  current_courses: [],
  continue_learning: null,
  weak_subjects: [],
  weak_topics: [],
  recent_activity: [],
  next_step: nextStep,
  week,
  ...overrides,
});

// Summary for the dashboard; empty/benign answers for the child widgets.
const mockGets = (dashboard) => {
  api.get.mockImplementation((url) => {
    if (url === '/api/dashboard/summary') return Promise.resolve({ data: typeof dashboard === 'function' ? dashboard() : dashboard });
    if (url === '/api/gamification/profile') return Promise.resolve({ data: { xp_points: 0, current_streak_days: 0 } });
    return Promise.reject(new Error(`unmocked ${url}`));
  });
};

const LocationProbe = () => <div data-testid="path">{useLocation().pathname + useLocation().search}</div>;

const renderHome = () =>
  render(
    <GamificationNotifyProvider>
      <MemoryRouter initialEntries={['/']}>
        <Routes>
          <Route path="/" element={<DashboardModule />} />
          <Route path="*" element={<LocationProbe />} />
        </Routes>
      </MemoryRouter>
    </GamificationNotifyProvider>
  );

describe('Home (DashboardModule)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.setItem('pathwaygh_user', JSON.stringify({ full_name: 'Ama Mensah', country: 'GH' }));
  });

  it('leads with the lesson to start when the next step is a course', async () => {
    mockGets(summary({
      kind: 'start', level: 'shs', course_id: 'shs-mathematics', course_title: 'SHS Core Mathematics',
      lesson_id: 'shs_math_alg_1', lesson_title: 'Introduction to Advanced Algebra',
      lesson_number: 1, lessons_total: 6, duration_minutes: 35,
    }));
    renderHome();
    expect(await screen.findByRole('heading', { name: 'Introduction to Advanced Algebra' })).toBeInTheDocument();
    expect(screen.getByText('SHS Core Mathematics · Lesson 1 of 6 · 35 min')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('link', { name: /start lesson/i }));
    expect(screen.getByTestId('path')).toHaveTextContent('/learn/shs-mathematics/lessons/shs_math_alg_1');
  });

  const resume = {
    course_id: 'jhs-maths', course_title: 'JHS Core Mathematics', lesson_id: 'mean', lesson_title: 'Finding the mean',
    lesson_number: 6, lessons_total: 9, status: 'assignment_due', attempts: 2, best_score: 60, has_assignment: true,
  };

  it('greets the pupil by name', async () => {
    mockGets(summary({ kind: 'continue' }, { resume }));
    renderHome();
    expect(await screen.findByRole('heading', { level: 1, name: /Good (morning|afternoon|evening), Ama/ })).toBeInTheDocument();
  });

  it('shows where the pupil stopped, with the assignment status, and continues the lesson', async () => {
    mockGets(summary({ kind: 'continue' }, { resume }));
    renderHome();
    expect(await screen.findByText('Continue where you left off')).toBeInTheDocument();
    expect(screen.getByText('JHS Core Mathematics · Lesson 6 of 9')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Finding the mean' })).toBeInTheDocument();
    expect(screen.getByText('Assignment not passed yet · best score 60%')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('link', { name: 'Continue lesson' }));
    expect(screen.getByTestId('path')).toHaveTextContent('/learn/jhs-maths/lessons/mean');
  });

  it('lists each course with how many lessons are passed', async () => {
    mockGets(summary({ kind: 'continue' }, {
      resume,
      overview: { courses_enrolled: 1, lessons_completed: 8, lessons_total: 9, quizzes_taken: 0, average_quiz_score: 0 },
      current_courses: [{ id: 'jhs-maths', title: 'JHS Core Mathematics', level: 'jhs', lessons_passed: 5, lessons_opened_before_assignments: 1, lessons_total: 9, lessons_completed: 8, progress: 89 }],
    }));
    renderHome();
    expect(await screen.findByText('5 of 9 passed · 1 opened before assignments')).toBeInTheDocument();
    expect(screen.getByRole('progressbar', { name: 'JHS Core Mathematics: 5 of 9 lessons passed' })).toHaveAttribute('aria-valuenow', '56');
    // Watched lessons are not passes: the ring counts passed lessons only.
    expect(screen.getByText('56%')).toBeInTheDocument();
  });

  it('says what happened this week from real counts', async () => {
    mockGets(summary({ kind: 'continue' }, { resume, this_week: { assignments_passed: 2, practice_questions: 1 } }));
    renderHome();
    expect(await screen.findByText('This week you passed 2 assignments and answered 1 practice question.')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: '1 active day this week' })).toBeInTheDocument();
    expect(screen.queryByText(/Nothing yet/)).not.toBeInTheDocument();
  });

  it('says nothing has happened yet instead of showing zeros', async () => {
    mockGets(summary({ kind: 'practice', level: 'university' }, { this_week: { assignments_passed: 0, practice_questions: 0 } }));
    renderHome();
    expect(await screen.findByRole('heading', { name: 'Nothing yet this week' })).toBeInTheDocument();
    expect(screen.getByText('Pass one assignment to get going.')).toBeInTheDocument();
    // One message only: the active-days heading is not shown alongside it.
    expect(screen.queryByText(/active day/)).not.toBeInTheDocument();
  });

  it('tells a school admin how many pupils are stuck, in one row to class progress', async () => {
    mockGets(summary({ kind: 'school_admin' }, { stuck_pupils: 3 }));
    renderHome();
    const row = await screen.findByTestId('home-stuck');
    expect(row).toHaveTextContent('3 pupils are stuck.See class progress');
    await userEvent.click(row);
    expect(screen.getByTestId('path')).toHaveTextContent('/school-admin?view=progress');
  });

  it('shows no stuck row when nobody is stuck', async () => {
    mockGets(summary({ kind: 'school_admin' }, { stuck_pupils: 0 }));
    renderHome();
    await screen.findByRole('button', { name: /open school dashboard/i });
    expect(screen.queryByTestId('home-stuck')).not.toBeInTheDocument();
  });

  it('asks for the class when the level is unknown, saves it, and refreshes', async () => {
    let step = { kind: 'choose_level' };
    mockGets(() => summary(step));
    api.put.mockImplementation(() => {
      step = { kind: 'start', level: 'jhs', course_id: 'jhs-english', course_title: 'JHS English', lesson_id: 'e1', lesson_title: 'Nouns', lesson_number: 1, lessons_total: 6, duration_minutes: null };
      return Promise.resolve({ data: { success: true } });
    });
    renderHome();
    await userEvent.click(await screen.findByRole('button', { name: 'JHS 2' }));
    expect(api.put).toHaveBeenCalledWith('/api/profile/me', { grade: 'JHS 2' });
    expect(await screen.findByRole('heading', { name: 'Nouns' })).toBeInTheDocument();
  });

  it('shows an error if the class cannot be saved', async () => {
    mockGets(summary({ kind: 'choose_level' }));
    api.put.mockRejectedValue({ response: { data: { detail: 'Server unavailable' } } });
    renderHome();
    await userEvent.click(await screen.findByRole('button', { name: 'SHS 1' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Server unavailable');
  });

  it('offers the quick quiz when there is no course to take', async () => {
    mockGets(summary({ kind: 'practice', level: 'university' }));
    renderHome();
    await userEvent.click(await screen.findByRole('button', { name: /start quick quiz/i }));
    expect(screen.getByTestId('path')).toHaveTextContent('/practice?quick=1');
  });

  it('does not offer the AI tutor on Home, which has no lesson or question to ask about', async () => {
    mockGets(summary({ kind: 'practice', level: 'university' }));
    renderHome();
    await screen.findByRole('button', { name: /start quick quiz/i });
    expect(screen.queryByRole('button', { name: /ai tutor/i })).not.toBeInTheDocument();
    expect(screen.queryByText(/career match/i)).not.toBeInTheDocument();
  });

  it('counts the active days this week instead of showing zeros', async () => {
    mockGets(summary({ kind: 'practice', level: 'university' }));
    renderHome();
    expect(await screen.findByRole('heading', { name: '1 active day this week' })).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByText(/0 XP/)).not.toBeInTheDocument());
  });
});
