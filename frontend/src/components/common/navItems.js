// Single source of truth for app navigation, shared by the desktop top bar
// (EcosystemNavigation) and the phone tab bar (MobileTabBar) so the two
// can't drift apart.
import { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import api from '../../services/api';
import { STORAGE_KEYS } from '../../constants/auth';
import {
  BookOpen, Building2, ClipboardCheck, Home, Layers, PencilLine, Shield, Trophy,
} from 'lucide-react';

// The learning menu every account sees, in this order. `primary` items are
// the phone tab bar's direct tabs; staff tools live under "More" there.
// `stuck` (school admins only) is how many pupils are stuck; the School tab
// then reads "School · 3 stuck".
export const getNavItems = (user, t, { stuck = 0 } = {}) => [
  { id: 'home', icon: Home, label: t('navHome'), path: '/', primary: true },
  { id: 'learn', icon: BookOpen, label: t('navLearn'), path: '/learn', primary: true },
  { id: 'practice', icon: PencilLine, label: t('navPractice'), path: '/practice', primary: true },
  { id: 'flashcards', icon: Layers, label: t('navFlashcards'), path: '/flashcards', primary: true },
  { id: 'progress', icon: Trophy, label: t('navProgress'), path: '/progress', primary: true },
  ...(user?.is_admin ? [{ id: 'admin', icon: Shield, label: t('navAdmin'), path: '/admin' }] : []),
  ...(user?.is_admin || user?.is_contributor
    ? [{ id: 'content', icon: ClipboardCheck, label: t('navContentTools'), path: '/content' }]
    : []),
  ...(user?.is_school_admin ? [{ id: 'school-admin', icon: Building2, label: schoolLabel(t('navSchoolAdmin'), stuck), path: '/school-admin' }] : []),
];

export const schoolLabel = (label, stuck) => (stuck > 0 ? `${label} · ${stuck} stuck` : label);

// How many of a school admin's pupils are stuck, for the School tab. Asked
// again on each page change (a teacher who unlocks a lesson sees the count
// drop), shared by the header and tab bar, and at most every 30 seconds.
let lastAsked = { at: 0, token: null, request: null };
const askStuck = () => {
  const now = Date.now();
  const token = localStorage.getItem(STORAGE_KEYS.TOKEN) || '';
  if (!lastAsked.request || lastAsked.token !== token || now - lastAsked.at > 30000) {
    lastAsked = {
      at: now,
      token,
      request: Promise.resolve()
        .then(() => api.get('/api/school/stuck-count'))
        .then((r) => r.data?.stuck_pupils || 0)
        .catch(() => 0),
    };
  }
  return lastAsked.request;
};
export const resetStuckCount = () => {
  lastAsked = { at: 0, token: null, request: null };
};

export const useStuckCount = (user) => {
  const { pathname } = useLocation();
  const [stuck, setStuck] = useState(0);
  const isSchoolAdmin = Boolean(user?.is_school_admin);
  useEffect(() => {
    if (!isSchoolAdmin) return undefined;
    let cancelled = false;
    askStuck().then((count) => {
      if (!cancelled) setStuck(count);
    });
    return () => {
      cancelled = true;
    };
  }, [isSchoolAdmin, pathname]);
  return isSchoolAdmin ? stuck : 0;
};

// The active item is derived from the URL, not remembered from the last
// click - deep links, refreshes, the back button and in-page links all stay
// correct. Longest matching path wins, so /learn/x/lessons/y -> Learn and
// "/" only matches the home page itself.
export const useActiveNavId = (items) => {
  const { pathname } = useLocation();
  const isOnPath = (path) =>
    path === '/' ? pathname === '/' || pathname === '/home' : pathname === path || pathname.startsWith(`${path}/`);
  return items
    .filter((item) => isOnPath(item.path))
    .sort((a, b) => b.path.length - a.path.length)[0]?.id;
};
