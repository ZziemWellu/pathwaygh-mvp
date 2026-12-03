import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import AppHeader from './AppHeader';
import MobileTabBar from './MobileTabBar';
import { resetStuckCount } from './navItems';
import { LanguageProvider } from '../../contexts/LanguageContext';
import api from '../../services/api';

vi.mock('../../services/api', () => ({ default: { get: vi.fn() } }));

const head = { full_name: 'Mrs Owusu', is_school_admin: true };
const renderWith = (ui) =>
  render(
    <LanguageProvider>
      <MemoryRouter initialEntries={['/']}>{ui}</MemoryRouter>
    </LanguageProvider>
  );

describe('School tab stuck count', () => {
  beforeEach(() => {
    resetStuckCount();
    api.get.mockReset();
  });

  it('shows how many pupils are stuck on the School tab', async () => {
    api.get.mockResolvedValue({ data: { stuck_pupils: 3 } });
    renderWith(<AppHeader user={head} />);
    expect(await screen.findByRole('link', { name: 'School · 3 stuck' })).toHaveAttribute('href', '/school-admin');
    expect(api.get).toHaveBeenCalledWith('/api/school/stuck-count');
  });

  it('shows the plain label when nobody is stuck', async () => {
    api.get.mockResolvedValue({ data: { stuck_pupils: 0 } });
    renderWith(<AppHeader user={head} />);
    expect(await screen.findByRole('link', { name: 'School' })).toBeInTheDocument();
  });

  it('never asks for pupils', () => {
    renderWith(<AppHeader user={{ full_name: 'Ama' }} />);
    expect(api.get).not.toHaveBeenCalled();
  });

  it('shows the count in the phone menu too', async () => {
    api.get.mockResolvedValue({ data: { stuck_pupils: 2 } });
    renderWith(<MobileTabBar user={head} onLogout={vi.fn()} />);
    await userEvent.click(screen.getByRole('button', { name: 'More' }));
    expect(await screen.findByRole('button', { name: /School · 2 stuck/ })).toBeInTheDocument();
  });
});
