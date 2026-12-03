import { render, screen } from '@testing-library/react';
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
    lesson('1', { status: 'passed', best_score: 80, watched: true }),
    lesson('2', { status: 'assignment_due', watched: true }),
    lesson('3', { status: 'locked', blocked_by: { id: '2', title: 'Lesson 2' } }),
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

  it('shows where the pupil stands with each lesson', async () => {
    api.get.mockResolvedValue({ data: COURSE });
    renderCourse();
    expect(await screen.findByText('Passed (80%)')).toBeInTheDocument();
    expect(screen.getByText('Assignment due')).toBeInTheDocument();
    expect(screen.getByText('Unlocked by teacher')).toBeInTheDocument();
    expect(screen.getByText('Open · No assignment yet')).toBeInTheDocument();
    expect(screen.getByText('Locked')).toBeInTheDocument();
    expect(screen.getByTestId('lesson-row-3')).toHaveTextContent('Pass the assignment for Lesson 2 to open this.');
  });

  it('does not open a locked lesson', async () => {
    api.get.mockResolvedValue({ data: COURSE });
    renderCourse();
    await userEvent.click(await screen.findByTestId('lesson-row-3'));
    expect(screen.queryByText('Lesson page')).not.toBeInTheDocument();
    await userEvent.click(screen.getByTestId('lesson-row-2'));
    expect(await screen.findByText('Lesson page')).toBeInTheDocument();
  });
});
