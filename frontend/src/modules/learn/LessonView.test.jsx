import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import LessonView from './LessonView';
import { GamificationNotifyProvider } from '../../contexts/GamificationNotifyContext';
import { LanguageProvider } from '../../contexts/LanguageContext';
import api from '../../services/api';

vi.mock('../../services/api', async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, default: { get: vi.fn(), post: vi.fn() } };
});

const LESSON = { id: 'ratio-1', title: 'Ratio', lesson_type: 'text', content: '# Ratio', watched: false, has_exercises: false };

const renderLesson = () =>
  render(
    <LanguageProvider>
    <GamificationNotifyProvider>
      <MemoryRouter initialEntries={['/learn/maths/lessons/ratio-1']}>
        <Routes>
          <Route path="/learn/:courseId/lessons/:lessonId" element={<LessonView />} />
        </Routes>
      </MemoryRouter>
    </GamificationNotifyProvider>
    </LanguageProvider>,
  );

describe('Lesson page', () => {
  beforeEach(() => vi.clearAllMocks());

  it('says when a teacher has not checked the lesson yet', async () => {
    api.get.mockResolvedValue({ data: { ...LESSON, is_draft: true } });
    renderLesson();
    expect(await screen.findByText(/a teacher hasn't checked this yet/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /report a problem/i })).toBeInTheDocument();
  });

  it('shows no draft note on a checked lesson, and credits reused material', async () => {
    api.get.mockResolvedValue({ data: { ...LESSON, is_draft: false, attribution: 'Open Maths by A. Teacher (CC BY 4.0)' } });
    renderLesson();
    expect(await screen.findByText(/adapted from: open maths/i)).toBeInTheDocument();
    expect(screen.queryByText(/a teacher hasn't checked/i)).not.toBeInTheDocument();
  });

  it('explains a locked lesson instead of showing it', async () => {
    api.get.mockRejectedValue({ response: { status: 403, data: { detail: { code: 'lesson_locked', message: 'Pass the assignment for Fractions to open this.' } } } });
    renderLesson();
    expect(await screen.findByTestId('lesson-locked')).toHaveTextContent('Pass the assignment for Fractions to open this.');
  });

  it('shows the video as a poster and loads no player until play is tapped', async () => {
    api.get.mockResolvedValue({ data: { ...LESSON, lesson_type: 'video', content: null, video_url: 'https://www.youtube.com/watch?v=abc', duration_minutes: 6, lesson_number: 6, lessons_total: 9 } });
    const { container } = renderLesson();
    expect(await screen.findByText('Lesson 6 of 9')).toBeInTheDocument();
    expect(screen.getByText('Watch the video · 6 min')).toBeInTheDocument();
    expect(screen.getByText('uses at least about 25 MB of data')).toBeInTheDocument();
    expect(screen.getByText("To save data, choose 144p in the video's settings.")).toBeInTheDocument();
    expect(container.querySelector('iframe')).toBeNull();
    expect(screen.getByRole('button', { name: 'Play the video: Ratio' })).toBeInTheDocument();
  });

  it('shows the lesson text under "The idea", and says when it is done', async () => {
    api.get.mockResolvedValue({ data: { ...LESSON, content: 'Share in a ratio.\n\n> Worked example: 2:3', watched: true } });
    renderLesson();
    expect(await screen.findByRole('heading', { name: 'The idea' })).toBeInTheDocument();
    expect(screen.getByText('Worked example: 2:3').closest('blockquote')).not.toBeNull();
    expect(screen.getByTestId('lesson-done')).toHaveTextContent('You read this lesson');
  });

  it('offers the assignment and a hint in the footer', async () => {
    api.get.mockImplementation((url) =>
      Promise.resolve({
        data: url.endsWith('/assignment')
          ? { questions_per_attempt: 10, pass_mark: 70, attempts: 0, passed: false, blocked: null, next_lesson: null }
          : { ...LESSON, status: 'assignment_due', watched: true },
      }),
    );
    localStorage.setItem('pathwaygh_token', 't');
    api.post.mockResolvedValue({ data: {} });
    renderLesson();
    expect(await screen.findByTestId('start-assignment')).toHaveTextContent('Start assignment · 10 questions');
    expect(await screen.findByRole('button', { name: /stuck\? ask for a hint/i })).toBeInTheDocument();
    localStorage.removeItem('pathwaygh_token');
  });

  it('offers the assignment as optional for a lesson done before assignments started', async () => {
    api.get.mockImplementation((url) =>
      Promise.resolve({
        data: url.endsWith('/assignment')
          ? { questions_per_attempt: 10, pass_mark: 70, attempts: 0, passed: true, opened_before_assignments: true, blocked: null, next_lesson: { id: 'l2', title: 'Next', open: true } }
          : { ...LESSON, status: 'passed', watched: true },
      }),
    );
    localStorage.setItem('pathwaygh_token', 't');
    api.post.mockResolvedValue({ data: {} });
    renderLesson();
    expect(await screen.findByTestId('optional-assignment')).toHaveTextContent('Take the assignment to count this lesson.');
    expect(screen.queryByText(/You passed this lesson/)).not.toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Take the assignment' })).toBeInTheDocument();
    localStorage.removeItem('pathwaygh_token');
  });
});
