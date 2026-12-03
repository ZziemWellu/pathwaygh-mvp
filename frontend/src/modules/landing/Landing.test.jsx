import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import Landing from './Landing';
import { LanguageProvider } from '../../contexts/LanguageContext';
import { BUSINESS } from '../../constants/business';
import api from '../../services/api';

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

  it('says plainly what the product is, with no slogan', () => {
    renderLanding();
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Short lessons and assignments for BECE and WASSCE, set by your school.');
    expect(screen.getByText(/Score 70% or more and the next lesson opens/)).toBeInTheDocument();
    expect(screen.getByText('Free for pupils. Courses for JHS and SHS, in English.')).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/AI-powered|ecosystem|full syllabus|certif/i);
  });

  it('shows how a lesson works in three steps', () => {
    renderLanding();
    const steps = screen.getByRole('heading', { name: 'How a lesson works' }).parentElement;
    expect(within(steps).getAllByRole('heading', { level: 3 }).map((h) => h.textContent)).toEqual(['Learn it', 'Prove it', 'Move on']);
  });

  it('shows real lessons from JHS Core Mathematics in the sample course', () => {
    renderLanding();
    const sample = screen.getByText('JHS Core Mathematics').closest('figure');
    expect(within(sample).getByText('Example pupil')).toBeInTheDocument();
    const titles = within(sample).getAllByRole('listitem').map((li) => li.querySelector('.row__title').textContent);
    expect(titles).toEqual([
      'Introduction to Statistics',
      'Finding the Mode',
      'Finding the Mean',
      'Measures of Central Tendency',
      'Drawing a Bar Graph',
    ]);
    expect(within(sample).getAllByText(/^Video · \d+ min$/).map((m) => m.textContent)).toEqual([
      'Video · 8 min', 'Video · 4 min', 'Video · 5 min', 'Video · 12 min', 'Video · 9 min',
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

  it('signs pupils in and sets up schools', async () => {
    const { onSignIn, onRegisterSchool, onGetStarted } = renderLanding();
    await userEvent.click(screen.getByRole('button', { name: 'Pupils: sign in' }));
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));
    expect(onSignIn).toHaveBeenCalledTimes(2);
    for (const button of screen.getAllByRole('button', { name: 'Set up my school' })) await userEvent.click(button);
    expect(onRegisterSchool).toHaveBeenCalledTimes(2);
    await userEvent.click(screen.getByRole('button', { name: /create an account/i }));
    expect(onGetStarted).toHaveBeenCalledTimes(1);
  });

  it('shows the business name, city and phone, and the policy links', async () => {
    const { onShowPrivacy } = renderLanding();
    expect(screen.getByText(new RegExp(BUSINESS.location))).toBeInTheDocument();
    expect(screen.getByRole('link', { name: BUSINESS.phone })).toBeInTheDocument();
    for (const name of ['About', 'Terms', 'Contact']) expect(screen.getByRole('link', { name })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Privacy' }));
    expect(onShowPrivacy).toHaveBeenCalledTimes(1);
  });
});
