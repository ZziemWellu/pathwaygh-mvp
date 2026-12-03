import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import AssignmentView from './AssignmentView';
import api from '../../services/api';

vi.mock('../../services/api', async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, default: { get: vi.fn(), post: vi.fn() } };
});

const ATTEMPT = {
  id: 7,
  total_questions: 2,
  questions: [
    { id: 'q1', type: 'numeric', question: 'What is 2 + 3?', unit: 'cedis' },
    { id: 'q2', type: 'mcq', question: 'Pick yes', options: ['no', 'yes', 'maybe', 'never'] },
  ],
};

const overview = (extra = {}) => ({
  lesson: { id: 'l1', title: 'Adding' },
  status: 'assignment_due',
  questions_per_attempt: 2,
  pass_mark: 70,
  can_start: true,
  blocked: null,
  in_progress: null,
  last_result: null,
  next_lesson: { id: 'l2', title: 'Taking away', open: false },
  ...extra,
});

const FAILED = {
  attempt_id: 7,
  score: 50,
  passed: false,
  pass_mark: 70,
  correct_count: 1,
  total_questions: 2,
  solutions_seen: false,
  results: [
    { id: 'q1', question: 'What is 2 + 3?', is_correct: false, your_answer: '6', correct_answer: '5 cedis', explanation: '2 + 3 = 5.' },
    { id: 'q2', question: 'Pick yes', is_correct: true, your_answer: 'yes', correct_answer: 'yes', explanation: 'Yes.' },
  ],
  next_lesson: { id: 'l2', title: 'Taking away', open: false },
  wait: null,
};

const renderPage = () =>
  render(
    <MemoryRouter initialEntries={['/learn/maths/lessons/l1/assignment']}>
      <Routes>
        <Route path="/learn/:courseId/lessons/:lessonId/assignment" element={<AssignmentView />} />
        <Route path="/learn/:courseId/lessons/:lessonId" element={<p>Lesson page</p>} />
      </Routes>
    </MemoryRouter>,
  );

describe('Assignment page', () => {
  beforeEach(() => vi.clearAllMocks());

  it('asks one question at a time, with a number keyboard for typed answers, and sends only the answers', async () => {
    api.get.mockResolvedValue({ data: overview() });
    api.post.mockImplementation((url) => {
      if (url.endsWith('/assignment/attempts')) return Promise.resolve({ data: { attempt: ATTEMPT } });
      if (url.endsWith('/submit')) return Promise.resolve({ data: { ...FAILED, score: 100, passed: true, correct_count: 2, results: FAILED.results.map((r) => ({ ...r, is_correct: true })), next_lesson: { id: 'l2', title: 'Taking away', open: true } } });
      return Promise.resolve({ data: {} });
    });
    renderPage();
    await userEvent.click(await screen.findByTestId('begin-assignment'));

    expect(screen.getByTestId('question-progress')).toHaveTextContent('Question 1 of 2');
    expect(screen.queryByText('Pick yes')).not.toBeInTheDocument();
    const box = screen.getByLabelText('Your answer');
    expect(box).toHaveAttribute('inputmode', 'decimal');
    expect(screen.getByRole('button', { name: /stuck\? ask for a hint/i })).toBeInTheDocument();
    await userEvent.type(box, '5');
    await userEvent.click(screen.getByTestId('next-question'));

    expect(screen.getByTestId('question-progress')).toHaveTextContent('Question 2 of 2');
    await userEvent.click(screen.getByLabelText('yes'));
    await userEvent.click(screen.getByTestId('hand-in'));

    expect(api.post).toHaveBeenCalledWith('/api/learn/assignment-attempts/7/submit', { answers: { q1: '5', q2: 1 } });
    expect(await screen.findByTestId('assignment-verdict')).toHaveTextContent('You passed. The next lesson is open.');
    expect(screen.getByTestId('next-lesson')).toHaveTextContent('Next lesson: Taking away');
  });

  it('shows the worked solutions, and only then lets the pupil try again', async () => {
    api.get.mockResolvedValue({ data: overview() });
    api.post.mockImplementation((url) => {
      if (url.endsWith('/assignment/attempts')) return Promise.resolve({ data: { attempt: ATTEMPT } });
      if (url.endsWith('/submit')) return Promise.resolve({ data: FAILED });
      return Promise.resolve({ data: { success: true } });
    });
    renderPage();
    await userEvent.click(await screen.findByTestId('begin-assignment'));
    await userEvent.click(screen.getByTestId('next-question'));
    await userEvent.click(screen.getByTestId('hand-in'));

    expect(await screen.findByTestId('assignment-verdict')).toHaveTextContent('Not yet. You need 70% to pass.');
    expect(screen.getByTestId('assignment-score')).toHaveTextContent('50%');
    const tryAgain = screen.getByTestId('try-again');
    expect(tryAgain).toBeDisabled();

    await userEvent.click(screen.getByText(/worked solutions for the 1 you got wrong/i));
    expect(screen.getByText('2 + 3 = 5.')).toBeVisible();
    await waitFor(() => expect(tryAgain).toBeEnabled());
    expect(api.post).toHaveBeenCalledWith('/api/learn/assignment-attempts/7/solutions-seen');
  });

  it('asks for a short wait after many failed tries', async () => {
    const until = new Date(Date.now() + 90 * 1000).toISOString();
    api.get.mockResolvedValue({
      data: overview({ can_start: false, blocked: { code: 'wait', message: 'Wait', wait_until: until, seconds: 90 }, last_result: { ...FAILED, solutions_seen: true } }),
    });
    renderPage();
    expect(await screen.findByRole('status')).toHaveTextContent(/try again in 1:(29|30)/);
    expect(screen.getByRole('link', { name: 'go back to the lesson' })).toBeInTheDocument();
    expect(screen.getByTestId('try-again')).toBeDisabled();
  });

  it('says what to do before the assignment can start', async () => {
    api.get.mockResolvedValue({ data: overview({ can_start: false, blocked: { code: 'not_watched', message: 'Watch the lesson and mark it as watched first.' } }) });
    renderPage();
    expect(await screen.findByText('Watch the lesson and mark it as watched first.')).toBeInTheDocument();
    expect(screen.getByTestId('begin-assignment')).toBeDisabled();
  });
});
