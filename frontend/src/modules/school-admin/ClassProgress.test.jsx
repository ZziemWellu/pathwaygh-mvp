import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import ClassProgress from './ClassProgress';
import api from '../../services/api';

vi.mock('../../services/api', async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, default: { get: vi.fn(), post: vi.fn() } };
});

const PROGRESS = {
  stuck_after: 3,
  pupils: [
    {
      id: 5,
      full_name: 'Ama Mensah',
      grade: 'JHS 2',
      stuck_count: 1,
      last_active: '2026-11-30T10:00:00Z',
      courses: [
        {
          id: 'maths',
          title: 'Maths',
          lessons_total: 3,
          lessons_passed: 0,
          furthest_lesson: { id: 'm1', title: 'Mean', number: 1 },
          next_locked: { id: 'm2', title: 'Median' },
          stuck: [{ id: 'm1', title: 'Mean', failed_attempts: 3 }],
          lessons: [
            { id: 'm1', title: 'Mean', status: 'assignment_due', has_assignment: true, best_score: 40, attempts: 3, passed: false },
            { id: 'm2', title: 'Median', status: 'locked', has_assignment: true, best_score: null, attempts: 0, passed: false },
          ],
        },
      ],
    },
    {
      id: 6,
      full_name: 'Kofi Boateng',
      grade: 'JHS 2',
      stuck_count: 0,
      last_active: null,
      courses: [
        {
          id: 'maths',
          title: 'Maths',
          lessons_total: 3,
          lessons_passed: 1,
          furthest_lesson: { id: 'm2', title: 'Median', number: 2 },
          next_locked: null,
          stuck: [],
          lessons: [
            { id: 'm1', title: 'Mean', status: 'passed', has_assignment: true, best_score: 90, attempts: 1, passed: true },
            { id: 'm2', title: 'Median', status: 'passed', has_assignment: true, best_score: null, attempts: 0, passed: true, grandfathered: true },
          ],
        },
      ],
    },
    { id: 7, full_name: 'Esi Owusu', grade: 'JHS 3', stuck_count: 0, last_active: null, courses: [] },
  ],
};

describe('Class progress', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    api.get.mockImplementation((url) =>
      Promise.resolve({ data: url === '/api/school/class-progress' ? PROGRESS : { attempts: [], unlocks: [] } }),
    );
  });

  it('shows one class and course with a summary line and who is stuck', async () => {
    render(<ClassProgress />);
    expect(await screen.findByRole('heading', { level: 1, name: 'JHS 2 · Maths' })).toBeInTheDocument();
    expect(screen.getByText(/2 pupils · 1 stuck/)).toBeInTheDocument();
    const stuckBox = screen.getByRole('region', { name: 'Stuck' });
    expect(within(stuckBox).getByText('Ama Mensah')).toBeInTheDocument();
    expect(within(stuckBox).getByText('Lesson 1: Mean')).toBeInTheDocument();
    expect(within(stuckBox).getByText('3 attempts · best 40%')).toBeInTheDocument();
    expect(within(stuckBox).queryByText('Kofi Boateng')).not.toBeInTheDocument();
    // Another class: only its pupils, and none of them has started the course.
    await userEvent.selectOptions(screen.getByLabelText('Class'), 'JHS 3');
    expect(screen.getByText(/No pupil in JHS 3 has started Maths yet/)).toBeInTheDocument();
  });

  it('fills the score table: passed, not passed yet, not reached and done', async () => {
    render(<ClassProgress />);
    const table = await screen.findByRole('table');
    expect(within(table).getByRole('columnheader', { name: 'Lesson 1: Mean' })).toHaveAttribute('title', 'Mean');
    const [, ama, kofi] = within(table).getAllByRole('row');
    expect(within(ama).getByText('40')).toHaveClass('text-not-passed');
    expect(ama).toHaveTextContent('not reached');
    expect(within(kofi).getByText('90')).toHaveClass('text-action');
    expect(kofi).toHaveTextContent('done');
    expect(kofi).toHaveTextContent('–');
  });

  it('loads a pupil\'s history only when it is opened', async () => {
    render(<ClassProgress />);
    await screen.findByRole('table');
    expect(api.get).toHaveBeenCalledTimes(1);
  });

  it('downloads the table for the chosen class and course', async () => {
    window.URL.createObjectURL = vi.fn(() => 'blob:x');
    window.URL.revokeObjectURL = vi.fn();
    render(<ClassProgress />);
    api.get.mockResolvedValueOnce({ data: 'Pupil' });
    await userEvent.click(await screen.findByRole('button', { name: 'Download spreadsheet' }));
    expect(api.get).toHaveBeenLastCalledWith('/api/school/class-progress/export.csv', { params: { course: 'maths', grade: 'JHS 2' }, responseType: 'blob' });
  });

  it('says the download needs the licence when the server refuses it', async () => {
    render(<ClassProgress />);
    api.get.mockRejectedValueOnce({ response: { status: 402 } });
    await userEvent.click(await screen.findByRole('button', { name: 'Download spreadsheet' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('part of the school licence');
  });

  it('unlocks the next lesson only with a reason', async () => {
    api.post.mockResolvedValue({ data: { success: true } });
    render(<ClassProgress />);
    await userEvent.click(await screen.findByRole('button', { name: 'Unlock next lesson' }));
    const unlock = screen.getByRole('button', { name: 'Unlock' });
    expect(unlock).toBeDisabled();
    await userEvent.type(screen.getByLabelText(/reason for unlocking median for ama mensah/i), 'Worked through it with me');
    await userEvent.click(unlock);
    await waitFor(() =>
      expect(api.post).toHaveBeenCalledWith('/api/school/students/5/unlock', { lesson_id: 'm2', reason: 'Worked through it with me' }),
    );
  });
});
