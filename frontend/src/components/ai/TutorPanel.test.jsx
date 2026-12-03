import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import AskTutorButton from './AskTutorButton';
import { resetAiStatus } from './aiStatus';
import api from '../../services/api';

vi.mock('../../services/api', () => ({
  default: { get: vi.fn(), post: vi.fn() },
}));

const NOTICE = 'This is an AI helper, not a person.';

const openPanel = async (context = { lessonId: 7 }) => {
  render(<AskTutorButton context={context} />);
  await userEvent.click(await screen.findByRole('button', { name: /stuck\? ask for a hint/i }));
  return screen.getByRole('dialog', { name: 'AI tutor' });
};

describe('AI tutor panel', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    resetAiStatus();
    api.get.mockResolvedValue({ data: { available: true, notice: NOTICE } });
  });

  it('shows no hint button at all while the tutor is not switched on for pupils', async () => {
    api.get.mockResolvedValue({ data: { available: false, reason: 'tutor_off', message: "The tutor isn't switched on yet.", notice: NOTICE } });
    render(<AskTutorButton context={{ lessonId: 7 }} />);
    await waitFor(() => expect(api.get).toHaveBeenCalledWith('/api/tutor/status'));
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(screen.queryByRole('button', { name: /stuck\? ask for a hint/i })).not.toBeInTheDocument();
  });

  it('opens only from the "Stuck? Ask for a hint" button and always shows the AI notice', async () => {
    const panel = await openPanel();
    expect(panel).toBeInTheDocument();
    expect(await screen.findByRole('note')).toHaveTextContent('AI helper');
  });

  it('sends the lesson or question it was opened from, and keeps the conversation', async () => {
    api.post.mockResolvedValue({ data: { conversation_id: 42, response: 'What have you tried?', safe_help: false } });
    await openPanel({ subjectId: 'mathematics', questionId: 'math_001' });
    const input = await screen.findByRole('textbox', { name: /your question/i });
    await userEvent.type(input, 'I am stuck{enter}');
    expect(await screen.findByText('What have you tried?')).toBeInTheDocument();
    expect(api.post).toHaveBeenCalledWith('/api/tutor/chat', expect.objectContaining({
      message: 'I am stuck', subject_id: 'mathematics', question_id: 'math_001', mode: 'learn',
    }));

    await userEvent.type(input, 'still stuck{enter}');
    expect(api.post).toHaveBeenLastCalledWith('/api/tutor/chat', expect.objectContaining({ conversation_id: 42 }));
  });

  it('explains plainly when consent has not been recorded, and offers no input', async () => {
    api.get.mockResolvedValue({
      data: { available: false, reason: 'consent_required', message: 'The AI tutor is switched off for your account until your school records that your parent or guardian agrees.', notice: NOTICE },
    });
    await openPanel();
    expect(await screen.findByRole('status')).toHaveTextContent(/parent or guardian agrees/);
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
    expect(screen.getByRole('note')).toHaveTextContent('AI helper');
  });

  it('shows the safe-help reply for a red-flagged message', async () => {
    api.post.mockResolvedValue({ data: { conversation_id: 3, response: 'Please talk to a parent, a teacher or another adult you trust.', safe_help: true } });
    await openPanel();
    await userEvent.type(await screen.findByRole('textbox', { name: /your question/i }), 'help{enter}');
    expect(await screen.findByText(/adult you trust/)).toBeInTheDocument();
  });

  it('stops when the conversation reaches its limit', async () => {
    api.post.mockRejectedValue({ response: { status: 409, data: { detail: { code: 'limit_reached', message: 'This conversation has reached its limit of 50 messages.' } } } });
    await openPanel();
    await userEvent.type(await screen.findByRole('textbox', { name: /your question/i }), 'one more{enter}');
    expect(await screen.findByRole('status')).toHaveTextContent(/limit of 50/);
  });

  it('closes', async () => {
    await openPanel();
    await userEvent.click(screen.getByRole('button', { name: 'Close AI tutor' }));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });
});
