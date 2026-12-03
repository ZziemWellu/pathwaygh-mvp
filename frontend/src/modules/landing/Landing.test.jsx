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
});
