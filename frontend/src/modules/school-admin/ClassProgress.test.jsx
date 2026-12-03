import { render, screen, waitFor } from '@testing-library/react';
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
            { id: 'm1', title: 'Mean', status: 'assignment_due', has_assignment: true, best_score: 40 },
            { id: 'm2', title: 'Median', status: 'locked', has_assignment: true, best_score: null },
          ],
        },
      ],
    },
    { id: 6, full_name: 'Kofi Boateng', grade: 'JHS 2', stuck_count: 0, courses: [] },
  ],
};

describe('Class progress', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    api.get.mockImplementation((url) =>
      Promise.resolve({ data: url === '/api/school/class-progress' ? PROGRESS : { attempts: [], unlocks: [] } }),
    );
  });

  it('shows each pupil\'s furthest lesson, best scores and who is stuck', async () => {
    render(<ClassProgress />);
    expect(await screen.findByText('1. Mean')).toBeInTheDocument();
    expect(screen.getByText('Stuck')).toBeInTheDocument();
    expect(screen.getByText('Mean: 40%')).toBeInTheDocument();
    await userEvent.click(screen.getByLabelText(/only stuck pupils/i));
    expect(screen.queryByText('Kofi Boateng')).not.toBeInTheDocument();
  });

  it('loads a pupil\'s history only when it is opened', async () => {
    render(<ClassProgress />);
    await screen.findByText('1. Mean');
    expect(api.get).toHaveBeenCalledTimes(1);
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
