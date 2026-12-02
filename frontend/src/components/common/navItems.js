// Single source of truth for app navigation, shared by the desktop top bar
// (EcosystemNavigation) and the phone tab bar (MobileTabBar) so the two
// can't drift apart.
import { useLocation } from 'react-router-dom';
import {
  BookOpen, Building2, ClipboardCheck, Home, Layers, PencilLine, Shield, Trophy,
} from 'lucide-react';

// The learning menu every account sees, in this order. `primary` items are
// the phone tab bar's direct tabs; staff tools live under "More" there.
export const getNavItems = (user, t) => [
  { id: 'home', icon: Home, label: t('navHome'), path: '/', primary: true },
  { id: 'learn', icon: BookOpen, label: t('navLearn'), path: '/learn', primary: true },
  { id: 'practice', icon: PencilLine, label: t('navPractice'), path: '/practice', primary: true },
  { id: 'flashcards', icon: Layers, label: t('navFlashcards'), path: '/flashcards', primary: true },
  { id: 'progress', icon: Trophy, label: t('navProgress'), path: '/progress', primary: true },
  ...(user?.is_admin ? [{ id: 'admin', icon: Shield, label: t('navAdmin'), path: '/admin' }] : []),
  ...(user?.is_admin || user?.is_contributor
    ? [{ id: 'content', icon: ClipboardCheck, label: t('navContentTools'), path: '/content' }]
    : []),
  ...(user?.is_school_admin ? [{ id: 'school-admin', icon: Building2, label: t('navSchoolAdmin'), path: '/school-admin' }] : []),
];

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
