import React from 'react';
import { Link } from 'react-router-dom';
import { useLanguage } from '../../contexts/LanguageContext';
import { getNavItems, useActiveNavId, useStuckCount } from './navItems';

export const initialsOf = (name = '') =>
  name
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('') || '?';

// "Learning Hotspot", the menu (desktop and tablet; phones use the tab bar)
// and the person's initials, which open their profile.
const AppHeader = ({ user }) => {
  const { t } = useLanguage();
  const stuck = useStuckCount(user);
  const items = getNavItems(user, t, { stuck });
  const activeId = useActiveNavId(items);
  const name = user?.full_name || user?.name || t('student');

  return (
    <header className="app-header">
      <Link to="/" className="app-header__brand">Learning Hotspot</Link>
      <nav className="app-header__nav" aria-label="Main">
        {items.map((item) => (
          <Link
            key={item.id}
            to={item.path}
            className={`topnav__item${activeId === item.id ? ' is-active' : ''}`}
            aria-current={activeId === item.id ? 'page' : undefined}
          >
            {item.label}
          </Link>
        ))}
      </nav>
      <div className="app-header__end">
        <Link to="/profile" className="initials" title={name}>
          <span aria-hidden="true">{initialsOf(name)}</span>
          <span className="visually-hidden">{`${name}: ${t('navProfile')}`}</span>
        </Link>
      </div>
    </header>
  );
};

export default AppHeader;
