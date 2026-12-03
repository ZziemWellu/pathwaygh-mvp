import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import AssignmentsPanel from './AssignmentsPanel';
import api from '../../services/api';

vi.mock('../../services/api', async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, default: { get: vi.fn(), post: vi.fn(), put: vi.fn(), patch: vi.fn() } };
});

const counts = (approved, draft) => ({ approved, draft, rejected: 0, available: approved + draft });
const COVERAGE = {
  serving_drafts: false,
  lessons_without_assignment: [],
  courses: [{
    id: 1, slug: 'jhs-mathematics', title: 'JHS Maths', level: 'jhs', test_out_enabled: false,
    lessons: [{ id: 7, slug: 'mean', title: 'Finding the Mean', questions: counts(7, 0), templates: counts(1, 1) }],
  }],
};
const TEMPLATE = {
  id: 'jhs-math-mean:mean_basic', title: 'basic', difficulty: 'easy', review_status: 'pending_review', in_code: true,
  samples: [1, 2, 3].map((n) => ({ question: `Find the mean of: ${n}, ${n}`, answer: n, tolerance: 0, unit: null, explanation: `Mean = ${n}.` })),
};

describe('Assignments in Content tools', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    api.get.mockImplementation((url) => {
      if (url.endsWith('/templates')) return Promise.resolve({ data: { templates: [TEMPLATE] } });
      if (url.endsWith('/questions')) return Promise.resolve({ data: { questions: [] } });
      return Promise.resolve({ data: COVERAGE });
    });
    api.post.mockResolvedValue({ data: {} });
  });

  it('shows a template with three samples and approves the whole template', async () => {
    render(<AssignmentsPanel user={{ is_contributor: true }} />);
    expect(await screen.findByText('1 approved, 1 draft')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Questions' }));
    const card = await screen.findByTestId('template-jhs-math-mean:mean_basic');
    expect(card).toHaveTextContent('Find the mean of: 1, 1');
    expect(card).toHaveTextContent('Find the mean of: 3, 3');
    expect(card.querySelectorAll('li')).toHaveLength(3);
    await userEvent.click(screen.getByRole('button', { name: 'Approve template' }));
    expect(api.post).toHaveBeenCalledWith('/api/content/assignments/templates/jhs-math-mean%3Amean_basic/review', { decision: 'approve', note: null });
  });
});
