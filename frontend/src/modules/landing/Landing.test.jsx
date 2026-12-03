import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import Landing from './Landing';
import { LanguageProvider } from '../../contexts/LanguageContext';
import api from '../../services/api';
import { BUSINESS } from '../../constants/business';

vi.mock('../../services/api', async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, default: { get: vi.fn() } };
});

const PRICES = {
  free_student_limit: 40, first_term_free: true, pupils_free: true, currency: 'GHS',
  term_per_student_minor: 3000, year_per_student_minor: 8000,
};

const renderLanding = (props = {}) => {
  const handlers = { onGetStarted: vi.fn(), onRegisterSchool: vi.fn(), onSignIn: vi.fn(), onShowPrivacy: vi.fn(), ...props };
  render(<LanguageProvider><Landing {...handlers} /></LanguageProvider>);
  return handlers;
};

describe('Landing', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    api.get.mockResolvedValue({ data: PRICES });
  });

  it('explains the product and lists the five supported countries', () => {
    renderLanding();
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Learn it, prove it,move on.');
    for (const country of ['Ghana', 'Nigeria', 'Sierra Leone', 'Liberia', 'The Gambia']) {
      expect(screen.getByText(country)).toBeInTheDocument();
    }
  });

  it('shows real lessons from JHS Core Mathematics for an example pupil', () => {
    renderLanding();
    const sample = screen.getByText('JHS Core Mathematics').closest('figure');
    expect(within(sample).getByText('Example pupil')).toBeInTheDocument();
    const titles = within(sample).getAllByRole('listitem').map((li) => li.querySelector('.landing__excerpt-title').textContent);
    expect(titles).toEqual([
      'Introduction to Statistics',
      'Finding the Mode',
      'Finding the Mean',
      'Measures of Central Tendency',
      'Drawing a Bar Graph',
    ]);
    expect(within(sample).getByText('100%')).toBeInTheDocument();
    expect(within(sample).getByText(/Assignment due/)).toBeInTheDocument();
  });

  it('shows the prices from the server', async () => {
    renderLanding();
    expect(await screen.findByText('GH₵30')).toBeInTheDocument();
    expect(screen.getByText('GH₵80')).toBeInTheDocument();
    expect(screen.getByText('Up to 40 pupils')).toBeInTheDocument();
    expect(screen.getByText('Always free')).toBeInTheDocument();
    expect(api.get).toHaveBeenCalledWith('/api/payment/prices', { params: { country: 'GH' } });
  });

  it('starts student sign-up from every "get started" button', async () => {
    const { onGetStarted, onRegisterSchool } = renderLanding();
    for (const button of screen.getAllByRole('button', { name: /get started|start learning/i })) {
      await userEvent.click(button);
    }
    expect(onGetStarted).toHaveBeenCalled();
    expect(onRegisterSchool).not.toHaveBeenCalled();
  });

  it('starts school sign-up from both school buttons', async () => {
    const { onGetStarted, onRegisterSchool } = renderLanding();
    await userEvent.click(screen.getByRole('button', { name: /i'm a school/i }));
    await userEvent.click(screen.getByRole('button', { name: /create a school account/i }));
    expect(onRegisterSchool).toHaveBeenCalledTimes(2);
    expect(onGetStarted).not.toHaveBeenCalled();
  });

  it('shows the business name, city and phone', () => {
    renderLanding();
    expect(screen.getByText(new RegExp(BUSINESS.location))).toBeInTheDocument();
    expect(screen.getByRole('link', { name: BUSINESS.phone })).toBeInTheDocument();
  });

  it('goes to sign-in and privacy', async () => {
    const { onSignIn, onShowPrivacy } = renderLanding();
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));
    await userEvent.click(screen.getByRole('button', { name: 'Privacy Policy' }));
    expect(onSignIn).toHaveBeenCalledTimes(1);
    expect(onShowPrivacy).toHaveBeenCalledTimes(1);
  });

  const STATUS = {
    tutor_for_pupils: false,
    whatsapp_summaries: false,
    lesson_languages: ['en'],
    countries: [
      { code: 'GH', courses: 12, practice_questions: 2090 },
      { code: 'NG', courses: 0, practice_questions: 64 },
      { code: 'SL', courses: 0, practice_questions: 64 },
      { code: 'LR', courses: 0, practice_questions: 64 },
      { code: 'GM', courses: 0, practice_questions: 0 },
    ],
  };
  const withStatus = (status) =>
    api.get.mockImplementation((url) => Promise.resolve({ data: url === '/api/public/status' ? status : PRICES }));

  it('marks what is coming: the tutor, WhatsApp summaries, and lessons in English for now', async () => {
    withStatus(STATUS);
    renderLanding();
    expect(await screen.findByText('Lessons in English for now')).toBeInTheDocument();
    const tutorCard = screen.getByRole('heading', { name: /Practice with an AI tutor/ }).closest('article');
    expect(within(tutorCard).getByText('Coming soon')).toBeInTheDocument();
    expect(screen.getByText(/checks its own maths/).closest('p')).toHaveTextContent('checks its own maths Coming soon, and flashcards');
    const parents = screen.getByRole('heading', { name: /Parents & schools/ }).closest('article');
    expect(within(parents).getByText('Coming soon')).toBeInTheDocument();
    expect(within(parents).getByText(/class rosters/)).toHaveTextContent(
      'Weekly WhatsApp progress summaries for guardians Coming soon, and class rosters and completion reports for schools.'
    );
    // Every card and sentence is still there.
    expect(screen.getByText(/in English, Twi and Nigerian Pidgin\./)).toBeInTheDocument();
    expect(screen.getAllByRole('article')).toHaveLength(4);
  });

  it('drops the tags once the tutor and WhatsApp are live', async () => {
    withStatus({ ...STATUS, tutor_for_pupils: true, whatsapp_summaries: true, lesson_languages: ['en', 'tw'] });
    renderLanding();
    expect(await screen.findByTestId('country-GH')).toHaveTextContent('Available');
    expect(screen.queryByText('Coming soon', { selector: 'h3 *, p *' })).not.toBeInTheDocument();
    expect(screen.queryByText('Lessons in English for now')).not.toBeInTheDocument();
  });

  it('tags each country by what it has', async () => {
    withStatus(STATUS);
    renderLanding();
    expect(await screen.findByTestId('country-GH')).toHaveTextContent('GhanaAvailable');
    for (const code of ['NG', 'SL', 'LR']) {
      expect(screen.getByTestId(`country-${code}`)).toHaveTextContent('Practice questions');
    }
    expect(screen.getByTestId('country-GM')).toHaveTextContent('The GambiaComing soon');
  });

  it('claims nothing while the status is unknown', () => {
    renderLanding();
    expect(screen.queryByText('Coming soon')).not.toBeInTheDocument();
    expect(screen.queryByText('Available')).not.toBeInTheDocument();
  });

  it('explains the real flow in three steps', () => {
    renderLanding();
    const steps = within(document.getElementById('how')).getAllByRole('heading', { level: 3 }).map((h) => h.textContent);
    expect(steps).toEqual(['Watch or read the lesson', 'Pass the 10-question assignment', 'The next lesson opens']);
    expect(screen.getByText(/Score 70% to pass\. Miss it and you read the worked answers, then try again with new numbers\./)).toBeInTheDocument();
    expect(screen.getByText(/your teacher sees who is stuck/)).toBeInTheDocument();
  });
});
