import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import AdminLessonEditor from './AdminLessonEditor';
import api from '../../services/api';

vi.mock('../../services/api', () => ({ default: { get: vi.fn(), put: vi.fn() } }));

const SYLLABUS = {
  levels: [{
    name: 'JHS 3',
    subjects: [{
      name: 'Mathematics',
      strands: [
        { name: 'Number', topics: [{ id: 'jhs3.maths.number.number-numeration', name: 'Whole numbers' }] },
        { name: 'Handling Data', topics: [{ id: 'jhs3.maths.data.averages', name: 'Averages' }] },
      ],
    }],
  }],
};
const LESSON = { id: 7, course_id: 1, slug: 'jhs_math_stats_mean', title: 'Finding the Mean', lesson_type: 'video', syllabus_topic: null, exercises: [] };

const renderEditor = () =>
  render(
    <MemoryRouter initialEntries={['/admin/lessons/7']}>
      <Routes><Route path="/admin/lessons/:lessonId" element={<AdminLessonEditor />} /></Routes>
    </MemoryRouter>
  );

describe('AdminLessonEditor syllabus topic', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(window, 'alert').mockImplementation(() => {});
    api.get.mockImplementation((url) =>
      Promise.resolve({ data: url === '/api/content/syllabus' ? SYLLABUS : LESSON })
    );
    api.put.mockResolvedValue({ data: {} });
  });

  it('offers the syllabus topics grouped by strand and saves the chosen one', async () => {
    renderEditor();
    const select = await screen.findByLabelText('Syllabus topic');
    expect(await within(select).findByRole('group', { name: 'JHS 3 · Mathematics · Handling Data' })).toBeInTheDocument();
    await userEvent.selectOptions(select, 'jhs3.maths.data.averages');
    await userEvent.click(screen.getByRole('button', { name: 'Save Lesson' }));
    expect(api.put).toHaveBeenCalledWith('/api/admin/lessons/7', expect.objectContaining({ syllabus_topic: 'jhs3.maths.data.averages' }));
  });

  it("offers the map of the lesson's course country", async () => {
    api.get.mockImplementation((url) =>
      Promise.resolve({ data: url === '/api/content/syllabus' ? SYLLABUS : { ...LESSON, course_country: 'NG' } })
    );
    renderEditor();
    await screen.findByLabelText('Syllabus topic');
    await waitFor(() => expect(api.get).toHaveBeenCalledWith('/api/content/syllabus', { params: { country: 'NG' } }));
  });

  it('can clear the topic', async () => {
    api.get.mockImplementation((url) =>
      Promise.resolve({ data: url === '/api/content/syllabus' ? SYLLABUS : { ...LESSON, syllabus_topic: 'jhs3.maths.data.averages' } })
    );
    renderEditor();
    const select = await screen.findByLabelText('Syllabus topic');
    await within(select).findByRole('option', { name: 'Averages' });
    expect(select).toHaveValue('jhs3.maths.data.averages');
    await userEvent.selectOptions(select, '');
    await userEvent.click(screen.getByRole('button', { name: 'Save Lesson' }));
    expect(api.put).toHaveBeenCalledWith('/api/admin/lessons/7', expect.objectContaining({ syllabus_topic: null }));
  });
});
