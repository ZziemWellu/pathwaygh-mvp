import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Menu, X } from 'lucide-react';
import { useLanguage } from '../../contexts/LanguageContext';
import { useModalA11y } from '../../hooks/useModalA11y';
import { getNavItems, useActiveNavId, useStuckCount } from './navItems';

// Phone navigation: a bottom tab bar with Home, Learn, Practice, Flashcards
// and Progress. Staff and content editors also get "More", a sheet with
// their tools. Hidden above 768px, where the header carries the menu.
const MobileTabBar = ({ user, onLogout }) => {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const { t } = useLanguage();
  const [moreOpen, setMoreOpen] = useState(false);
  const sheetRef = useRef(null);

  const stuck = useStuckCount(user);
  const items = getNavItems(user, t, { stuck });
  const activeId = useActiveNavId(items);
  const primary = items.filter((item) => item.primary);
  const secondary = items.filter((item) => !item.primary);
  const moreActive = secondary.some((item) => item.id === activeId);

  const closeMore = useCallback(() => setMoreOpen(false), []);
  useModalA11y({ isOpen: moreOpen, onClose: closeMore, containerRef: sheetRef });

  // Navigating anywhere (including browser back) closes the sheet.
  useEffect(() => {
    setMoreOpen(false);
  }, [pathname]);

  return (
    <>
      <nav className="tabbar" aria-label="Main">
        {primary.map((item) => {
          const active = activeId === item.id;
          return (
            <Link
              key={item.id}
              to={item.path}
              className={`tabbar__item${active ? ' is-active' : ''}`}
              aria-current={active ? 'page' : undefined}
            >
              <item.icon size={22} strokeWidth={active ? 2.25 : 1.75} aria-hidden="true" />
              <span className="tabbar__label">{item.label}</span>
            </Link>
          );
        })}
        {secondary.length > 0 && (
          <button
            type="button"
            className={`tabbar__item${moreActive || moreOpen ? ' is-active' : ''}`}
            aria-haspopup="dialog"
            aria-expanded={moreOpen}
            onClick={() => setMoreOpen((open) => !open)}
          >
            <Menu size={22} strokeWidth={1.75} aria-hidden="true" />
            <span className="tabbar__label">{t('navMore')}</span>
          </button>
        )}
      </nav>

      {moreOpen && (
        <div className="mobile-sheet__backdrop" onClick={closeMore}>
          <div
            ref={sheetRef}
            className="mobile-sheet"
            role="dialog"
            aria-modal="true"
            aria-label={t('navMore')}
            tabIndex={-1}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mobile-sheet__header">
              <span className="strong">{t('navMore')}</span>
              <button type="button" className="btn btn-ghost" aria-label="Close menu" onClick={closeMore}>
                <X size={20} aria-hidden="true" />
              </button>
            </div>
            <ul className="mobile-sheet__list">
              {secondary.map((item) => {
                const active = activeId === item.id;
                return (
                  <li key={item.id}>
                    <button
                      type="button"
                      className={`mobile-sheet__item${active ? ' is-active' : ''}`}
                      aria-current={active ? 'page' : undefined}
                      onClick={() => navigate(item.path)}
                    >
                      <item.icon size={20} aria-hidden="true" />
                      {item.label}
                    </button>
                  </li>
                );
              })}
              <li>
                <button type="button" className="mobile-sheet__item" onClick={onLogout}>
                  {t('logout')}
                </button>
              </li>
            </ul>
          </div>
        </div>
      )}
    </>
  );
};

export default MobileTabBar;
