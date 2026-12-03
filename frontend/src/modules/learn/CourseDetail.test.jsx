import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import CourseDetail from './CourseDetail';
import { LanguageProvider } from '../../contexts/LanguageContext';
import api from '../../services/api';

vi.mock('../../services/api', async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, default: { get: vi.fn(), post: vi.fn() } };
});

const lesson = (id, extra) => ({ id, title: `Lesson ${id}`, lesson_type: 'video', watched: false, is_free_preview: false, ...extra });

const COURSE = {
  id: 'maths',
  title: 'Maths',
  level: 'jhs',
  description: 'd',
  enrolled: true,
  lessons: [
    lesson('1', { status: 'passed', best_score: 80, watched: true, duration_minutes: 5 }),
    lesson('0', { status: 'passed', best_score: null, grandfathered: true, opened_before_assignments: true }),
    lesson('2', { status: 'assignment_due', watched: true }),
    lesson('3', { status: 'locked', blocked_by: { id: '2', title: 'Lesson 2' }, locked_message: 'Pass the assignment for Lesson 2 to open this.' }),
    lesson('4', { status: 'unlocked' }),
    lesson('5', { status: 'open', no_assignment: true }),
  ],
};

const renderCourse = () =>
  render(
    <LanguageProvider>
      <MemoryRouter initialEntries={['/learn/maths']}>
        <Routes>
          <Route path="/learn/:courseId" element={<CourseDetail />} />
          <Route path="/learn/:courseId/lessons/:lessonId" element={<p>Lesson page</p>} />
        </Routes>
      </MemoryRouter>
    </LanguageProvider>,
  );

describe('Course page', () => {
  beforeEach(() => vi.clearAllMocks());

  it('shows the pass count and the pass mark', async () => {
    api.get.mockResolvedValue({ data: { ...COURSE, pass_mark: 70 } });
    renderCourse();
    // Done before assignments started is counted apart, never as a pass.
    expect(await screen.findByText('1 of 6 lessons passed · 1 opened before assignments · pass mark 70%')).toBeInTheDocument();
    expect(screen.getByText(/Lessons open one at a time\. Score 70% or more/)).toBeInTheDocument();
  });

  it('shows where the pupil stands with each lesson, never by colour alone', async () => {
    api.get.mockResolvedValue({ data: COURSE });
    renderCourse();
    expect(await screen.findByTestId('lesson-row-1')).toHaveTextContent('Passed, 80%');
    expect(screen.getByTestId('lesson-row-1')).toHaveTextContent('Video · 5 min');
    expect(screen.getByTestId('lesson-row-0')).toHaveTextContent('Opened before assignments');
    expect(screen.getByTestId('lesson-row-0')).not.toHaveTextContent('Passed');
    expect(screen.getByTestId('lesson-row-2')).toHaveTextContent('Assignment due');
    expect(screen.getByTestId('lesson-row-2')).toHaveClass('is-current-row');
    expect(screen.getByTestId('lesson-row-4')).toHaveTextContent('Unlocked by teacher');
    expect(screen.getByTestId('lesson-row-5')).toHaveTextContent('Open · No assignment yet');
    expect(screen.getByTestId('lesson-row-3')).toHaveTextContent('Locked');
  });

  it('explains a locked lesson where it is tapped, and does not open it', async () => {
    api.get.mockResolvedValue({ data: COURSE });
    renderCourse();
    const row = await screen.findByTestId('lesson-row-3');
    expect(row).not.toHaveTextContent('Pass the assignment for Lesson 2');
    await userEvent.click(within(row).getByRole('button'));
    expect(row).toHaveTextContent('Pass the assignment for Lesson 2 to open this.');
    expect(screen.queryByText('Lesson page')).not.toBeInTheDocument();
    await userEvent.click(within(screen.getByTestId('lesson-row-2')).getByRole('link'));
    expect(await screen.findByText('Lesson page')).toBeInTheDocument();
  });
});
