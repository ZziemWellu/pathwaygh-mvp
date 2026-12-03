import React, { useState, useEffect, lazy, Suspense } from 'react';
import { BrowserRouter, Routes, Route, Navigate, Link } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { getUser, isAuthenticated, login as authLogin, logout as authLogout, getCountry, setCountry as persistCountry, removeCountry } from './constants/auth';
import AppHeader from './components/common/AppHeader';
import MobileTabBar from './components/common/MobileTabBar';
import ConsentBanner from './components/consent/ConsentBanner';
import LanguageSwitcher from './components/LanguageSwitcher';
import { useLanguage } from './contexts/LanguageContext';
import { REMOVED_PATHS } from './constants/removedPaths';

// Route-level code splitting: each screen is its own chunk, so a pupil's
// phone downloads only the screens it opens. Staff, admin and content tools
// never load for a pupil.
const ChangePassword = lazy(() => import('./components/auth/ChangePassword'));
const Login = lazy(() => import('./components/auth/Login'));
const Register = lazy(() => import('./components/auth/Register'));
const SchoolRegister = lazy(() => import('./components/auth/SchoolRegister'));
const ForgotPassword = lazy(() => import('./components/auth/ForgotPassword'));
const CountrySelector = lazy(() => import('./components/CountrySelector'));
const Landing = lazy(() => import('./modules/landing/Landing'));
const PrivacyPolicy = lazy(() => import('./modules/legal/PrivacyPolicy'));
const TermsOfService = lazy(() => import('./modules/legal/TermsOfService'));
const RefundPolicy = lazy(() => import('./modules/legal/RefundPolicy'));
const ContactPage = lazy(() => import('./modules/legal/ContactPage'));
const AboutPage = lazy(() => import('./modules/about/AboutPage'));
const DashboardModule = lazy(() => import('./modules/dashboard/DashboardModule'));
const CourseGrid = lazy(() => import('./modules/learn/CourseGrid'));
const CourseDetail = lazy(() => import('./modules/learn/CourseDetail'));
const LessonView = lazy(() => import('./modules/learn/LessonView'));
const AssignmentView = lazy(() => import('./modules/learn/AssignmentView'));
const PracticeModule = lazy(() => import('./modules/practice/PracticeModule'));
const FlashcardsModule = lazy(() => import('./modules/flashcards/FlashcardsModule'));
const GamificationPage = lazy(() => import('./modules/gamification/GamificationPage'));
const ProfileModule = lazy(() => import('./modules/profile/ProfileModule'));
const AdminCourseList = lazy(() => import('./modules/admin/AdminCourseList'));
const AdminCourseEditor = lazy(() => import('./modules/admin/AdminCourseEditor'));
const AdminLessonEditor = lazy(() => import('./modules/admin/AdminLessonEditor'));
const ContentTools = lazy(() => import('./modules/content/ContentTools'));
const TutorSafety = lazy(() => import('./modules/school-admin/TutorSafety'));
const SchoolAdminDashboard = lazy(() => import('./modules/school-admin/SchoolAdminDashboard'));

// Pages anyone can open by address, signed in or not - Paystack's reviewers,
// parents and schools need them before they have an account.
const PUBLIC_PAGES = {
  '/terms': TermsOfService,
  '/refunds': RefundPolicy,
  '/contact': ContactPage,
  '/about': AboutPage,
  '/privacy': PrivacyPolicy,
};

const Loading = () => {
  const { t } = useLanguage();
  return <div className="loading" role="status">{t('loading')}</div>;
};

// Plain links: signed out, a full page load is what shows these pages.
const SignedOutFooter = ({ onPrivacy }) => {
  const { t } = useLanguage();
  return (
    <footer className="app-footer">
      <span>{t('copyright')}</span>
      <nav aria-label="Policies">
        <a href="/about">About</a>
        <a href="/terms">Terms</a>
        <a href="/refunds">Refunds</a>
        <a href="/contact">Contact</a>
        <button type="button" className="link-button" onClick={onPrivacy}>Privacy</button>
      </nav>
    </footer>
  );
};

const App = () => {
  const { t } = useLanguage();
  const [user, setUser] = useState(null);
  const [isAuth, setIsAuth] = useState(false);
  const [loading, setLoading] = useState(true);
  const [showLogin, setShowLogin] = useState(true);
  const [showForgotPassword, setShowForgotPassword] = useState(false);
  const [country, setCountryState] = useState(null);
  const [showPrivacy, setShowPrivacy] = useState(false);
  // First-time visitors (no country chosen on this device yet) see the
  // landing page; a returning device goes straight to sign-in as before.
  const [showLanding, setShowLanding] = useState(() => !getCountry());
  // Students and school staff sign up with different forms.
  const [registerAs, setRegisterAs] = useState('student');

  useEffect(() => {
    const userData = getUser();
    if (userData && isAuthenticated()) {
      setUser(userData);
      setIsAuth(true);
    }
    setCountryState(getCountry());
    setLoading(false);
  }, []);

  // Primary pupils get the same screens with larger text and buttons.
  useEffect(() => {
    const root = document.documentElement;
    if (isAuth && user?.level === 'primary') root.setAttribute('data-level', 'primary');
    else root.removeAttribute('data-level');
  }, [isAuth, user?.level]);

  const handleCountrySelect = (code) => {
    persistCountry(code);
    setCountryState(code);
  };

  const startRegistration = (as = 'student') => {
    setRegisterAs(as);
    setShowLanding(false);
    setShowForgotPassword(false);
    setShowLogin(false);
  };

  const startSignIn = () => {
    setShowLanding(false);
    setShowForgotPassword(false);
    setShowLogin(true);
  };

  const handleChangeCountry = () => {
    removeCountry();
    setCountryState(null);
  };

  const handleLogin = (userData, token) => {
    authLogin(userData, token);
    // The account's real country is the source of truth once logged in.
    persistCountry(userData.country);
    setCountryState(userData.country);
    setUser(userData);
    setIsAuth(true);
  };

  const handleLogout = () => {
    authLogout();
    setUser(null);
    setIsAuth(false);
  };

  if (loading) return <Loading />;

  if (!isAuth) {
    const PublicPage = PUBLIC_PAGES[window.location.pathname.replace(/\/+$/, '')];
    if (PublicPage) {
      return (
        <Suspense fallback={<Loading />}>
          <PublicPage onBack={() => window.location.assign('/')} />
        </Suspense>
      );
    }

    if (showPrivacy) {
      return (
        <Suspense fallback={<Loading />}>
          <PrivacyPolicy onBack={() => setShowPrivacy(false)} />
        </Suspense>
      );
    }

    if (showLanding) {
      return (
        <Suspense fallback={<Loading />}>
          <Landing onGetStarted={() => startRegistration('student')} onRegisterSchool={() => startRegistration('school')} onSignIn={startSignIn} onShowPrivacy={() => setShowPrivacy(true)} />
        </Suspense>
      );
    }

    // Registering needs a country (it scopes courses and questions); signing
    // in doesn't - the account already has one - so login skips the picker.
    const needsCountry = !country && !showLogin;
    return (
      <>
        <header className="app-header">
          <a className="app-header__brand" href="/">Learning Hotspot</a>
          <LanguageSwitcher />
        </header>
        <main id="main-content" className="app-main">
          <div style={{ maxWidth: '420px', margin: '0 auto' }}>
            <button type="button" className="back-link link-button" onClick={() => setShowLanding(true)}>
              <ArrowLeft size={20} aria-hidden="true" /> Back
            </button>
            <Suspense fallback={<Loading />}>
              {needsCountry ? (
                <CountrySelector onSelect={handleCountrySelect} />
              ) : showForgotPassword ? (
                <ForgotPassword onBackToLogin={() => setShowForgotPassword(false)} />
              ) : showLogin ? (
                <Login onSuccess={handleLogin} />
              ) : registerAs === 'school' ? (
                <SchoolRegister
                  onShowPrivacy={() => setShowPrivacy(true)}
                  onSuccess={(newUser, token) => {
                    // Open straight on the school dashboard once signed in.
                    window.history.replaceState({}, '', '/school-admin');
                    handleLogin(newUser, token);
                  }}
                />
              ) : (
                <Register onSuccess={() => setShowLogin(true)} onShowPrivacy={() => setShowPrivacy(true)} />
              )}
            </Suspense>
            {!needsCountry && (
              <ul className="rows" style={{ marginTop: '24px' }}>
                {!showLogin && !showForgotPassword && (
                  <li>
                    <button type="button" className="link-button" onClick={() => setRegisterAs(registerAs === 'school' ? 'student' : 'school')}>
                      {registerAs === 'school' ? "I'm a pupil. Create a pupil account" : 'Registering a school? Create a school account'}
                    </button>
                  </li>
                )}
                {!showForgotPassword && (
                  <li>
                    <button type="button" className="link-button" onClick={() => setShowLogin(!showLogin)}>
                      {showLogin ? t('needAccountRegister') : t('alreadyHaveAccountLogin')}
                    </button>
                  </li>
                )}
                {showLogin && !showForgotPassword && (
                  <li>
                    <button type="button" className="link-button" onClick={() => setShowForgotPassword(true)}>
                      {t('forgotPasswordLink')}
                    </button>
                  </li>
                )}
                {country && (
                  <li>
                    <button type="button" className="link-button" onClick={handleChangeCountry}>
                      {t('changeCountry')}
                    </button>
                  </li>
                )}
              </ul>
            )}
          </div>
        </main>
        <SignedOutFooter onPrivacy={() => setShowPrivacy(true)} />
      </>
    );
  }

  // A school-issued password has to be replaced before anything else.
  if (user?.must_change_password) {
    return (
      <Suspense fallback={<Loading />}>
        <ChangePassword user={user} onChanged={(updatedUser, token) => handleLogin(updatedUser, token)} onLogout={handleLogout} />
      </Suspense>
    );
  }

  return (
    <BrowserRouter>
      <a href="#main-content" className="skip-link">Skip to main content</a>
      <AppHeader user={user} />
      <ConsentBanner user={user} onVerified={(updatedUser) => setUser(updatedUser)} />

      <main id="main-content" className="app-main">
        <Suspense fallback={<Loading />}>
          <Routes>
            <Route path="/" element={<DashboardModule />} />
            <Route path="/home" element={<DashboardModule />} />
            <Route path="/learn" element={<CourseGrid user={user} />} />
            <Route path="/learn/:courseId" element={<CourseDetail />} />
            <Route path="/learn/:courseId/lessons/:lessonId" element={<LessonView />} />
            <Route path="/learn/:courseId/lessons/:lessonId/assignment" element={<AssignmentView />} />

            <Route path="/practice" element={<PracticeModule />} />
            <Route path="/flashcards" element={<FlashcardsModule />} />
            <Route path="/progress" element={<GamificationPage />} />
            <Route path="/profile" element={<ProfileModule onLogout={handleLogout} />} />

            {/* Admin (content authoring) — client-side check is UX only, real
                enforcement is server-side via require_admin on every /api/admin/* route */}
            <Route path="/admin" element={user?.is_admin ? <AdminCourseList /> : <Navigate to="/" />} />
            <Route path="/admin/courses/:courseId" element={user?.is_admin ? <AdminCourseEditor /> : <Navigate to="/" />} />
            <Route path="/admin/lessons/:lessonId" element={user?.is_admin ? <AdminLessonEditor /> : <Navigate to="/" />} />
            <Route path="/admin/tutor" element={user?.is_admin ? <div className="page"><TutorSafety title="AI tutor safety: all schools" /></div> : <Navigate to="/" />} />
            <Route path="/content" element={user?.is_admin || user?.is_contributor ? <ContentTools user={user} /> : <Navigate to="/" />} />
            <Route path="/school-admin" element={user?.is_school_admin ? <SchoolAdminDashboard /> : <Navigate to="/" />} />
            <Route path="/privacy" element={<PrivacyPolicy />} />
            <Route path="/terms" element={<TermsOfService />} />
            <Route path="/refunds" element={<RefundPolicy />} />
            <Route path="/contact" element={<ContactPage />} />
            <Route path="/about" element={<AboutPage />} />

            {REMOVED_PATHS.map((path) => (
              <Route key={path} path={path} element={<Navigate to="/" replace />} />
            ))}
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Suspense>
      </main>

      <footer className="app-footer">
        <span>{t('copyright')}</span>
        <nav aria-label="Policies">
          <Link to="/about">About</Link>
          <Link to="/terms">Terms</Link>
          <Link to="/refunds">Refunds</Link>
          <Link to="/contact">Contact</Link>
          <Link to="/privacy">{t('footerPrivacyPolicy')}</Link>
          <button type="button" className="link-button" onClick={handleLogout}>{t('logout')}</button>
        </nav>
        <LanguageSwitcher />
      </footer>

      <MobileTabBar user={user} onLogout={handleLogout} />
    </BrowserRouter>
  );
};

export default App;
