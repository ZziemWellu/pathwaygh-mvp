import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import MobileTabBar from './MobileTabBar';

vi.mock('../../services/api', () => ({ default: { get: vi.fn(() => Promise.resolve({ data: { stuck_pupils: 0 } })) } }));
import { LanguageProvider } from '../../contexts/LanguageContext';

const LocationProbe = () => <div data-testid="path">{useLocation().pathname}</div>;

const renderAt = (path, user = { full_name: 'Ama Mensah', email: 'ama@example.com' }, onLogout = vi.fn()) =>
  render(
    <LanguageProvider>
      <MemoryRouter initialEntries={[path]}>
        <MobileTabBar user={user} onLogout={onLogout} />
        <Routes>
          <Route path="*" element={<LocationProbe />} />
        </Routes>
      </MemoryRouter>
    </LanguageProvider>
  );

const tabBar = () => screen.getByRole('navigation', { name: 'Main' });
const staff = { full_name: 'Admin', is_admin: true, is_school_admin: true };

describe('MobileTabBar', () => {
  it('shows a pupil the five learning tabs, as links, and nothing else', () => {
    renderAt('/');
    expect(within(tabBar()).getAllByRole('link').map((link) => link.textContent)).toEqual(['Home', 'Learn', 'Practice', 'Flashcards', 'Progress']);
    expect(within(tabBar()).queryByRole('button')).not.toBeInTheDocument();
  });

  it('marks the tab for the current URL as the current page, including nested routes', () => {
    renderAt('/learn/shs-mathematics/lessons/1');
    expect(within(tabBar()).getByRole('link', { name: 'Learn' })).toHaveAttribute('aria-current', 'page');
    expect(within(tabBar()).getByRole('link', { name: 'Home' })).not.toHaveAttribute('aria-current');
  });

  it('navigates when a tab is pressed', async () => {
    renderAt('/');
    await userEvent.click(within(tabBar()).getByRole('link', { name: 'Practice' }));
    expect(screen.getByTestId('path')).toHaveTextContent('/practice');
  });

  it('gives staff a More sheet with their tools', async () => {
    renderAt('/', staff);
    await userEvent.click(within(tabBar()).getByRole('button', { name: 'More' }));
    const sheet = screen.getByRole('dialog', { name: 'More' });
    for (const label of ['Admin', 'Content tools', 'School']) {
      expect(within(sheet).getByRole('button', { name: label })).toBeInTheDocument();
    }
    for (const label of ['Explore', 'Community', 'Plan', 'Impact']) {
      expect(within(sheet).queryByRole('button', { name: label })).not.toBeInTheDocument();
    }
  });

  it('highlights More when the current page lives in the More sheet', () => {
    renderAt('/admin', staff);
    expect(within(tabBar()).getByRole('button', { name: 'More' }).className).toContain('is-active');
  });

  it('closes the sheet and navigates when an item is chosen', async () => {
    renderAt('/', { full_name: 'Admin', is_admin: true });
    await userEvent.click(within(tabBar()).getByRole('button', { name: 'More' }));
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Admin' }));
    expect(screen.getByTestId('path')).toHaveTextContent('/admin');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('closes the sheet on Escape', async () => {
    renderAt('/', staff);
    await userEvent.click(within(tabBar()).getByRole('button', { name: 'More' }));
    await userEvent.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('logs out from the sheet', async () => {
    const onLogout = vi.fn();
    renderAt('/', staff, onLogout);
    await userEvent.click(within(tabBar()).getByRole('button', { name: 'More' }));
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: /log ?out|sign out/i }));
    expect(onLogout).toHaveBeenCalledTimes(1);
  });
});
