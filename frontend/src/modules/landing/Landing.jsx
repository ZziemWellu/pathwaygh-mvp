import React, { useEffect, useState } from 'react';
import { ArrowRight, Bot, Check, Layers, Lock, PlayCircle, Users } from 'lucide-react';
import api from '../../services/api';
import { BUSINESS } from '../../constants/business';
import GhanaFlag from '../../components/common/GhanaFlag';
import NigeriaFlag from '../../components/common/NigeriaFlag';
import SierraLeoneFlag from '../../components/common/SierraLeoneFlag';
import LiberiaFlag from '../../components/common/LiberiaFlag';
import GambiaFlag from '../../components/common/GambiaFlag';
import LanguageSwitcher from '../../components/LanguageSwitcher';
import { countryAvailability, countryStatus, lessonsOnlyInEnglish, usePublicStatus } from '../../hooks/usePublicStatus';
import './Landing.css';

const COUNTRIES = [
  { code: 'GH', name: 'Ghana', Flag: GhanaFlag },
  { code: 'NG', name: 'Nigeria', Flag: NigeriaFlag },
  { code: 'SL', name: 'Sierra Leone', Flag: SierraLeoneFlag },
  { code: 'LR', name: 'Liberia', Flag: LiberiaFlag },
  { code: 'GM', name: 'The Gambia', Flag: GambiaFlag },
];

// The real flow, lesson by lesson (modules/assignments on the server).
const STEPS = [
  {
    title: 'Watch or read the lesson',
    body: "Each lesson is a short video or a page to read, following your country's syllabus.",
  },
  {
    title: 'Pass the 10-question assignment',
    body: 'Score 70% to pass. Miss it and you read the worked answers, then try again with new numbers.',
  },
  {
    title: 'The next lesson opens',
    body: 'Pass and the next lesson is yours, and your teacher sees who is stuck.',
  },
];

// A small "Coming soon" (or "Available") pill beside what it describes.
const Tag = ({ children, tone = 'soon' }) => (
  <span className={`landing__tag landing__tag--${tone}`}>{children}</span>
);

const FEATURES = [
  {
    icon: PlayCircle,
    tint: 'primary',
    title: 'Video courses',
    body: 'Short lessons for primary, JHS and SHS subjects, with progress tracking.',
  },
  {
    icon: Bot,
    tint: 'accent',
    title: 'Practice with an AI tutor',
    body: 'Exam-style quizzes, and a tutor that gives hints before answers and double-checks its maths with a calculator.',
    live: 'tutor_for_pupils',
  },
  {
    icon: Layers,
    tint: 'info',
    title: 'Flashcards & Word of the Day',
    body: "Spaced-repetition flashcards bring back what you're about to forget; a new word every day builds vocabulary.",
  },
  {
    icon: Users,
    tint: 'rose',
    title: 'Parents & schools in the loop',
    body: 'Weekly WhatsApp progress summaries for guardians, and class rosters and completion reports for schools.',
    // The tag goes after the WhatsApp sentence, not on the whole card.
    tagAfter: 'Weekly WhatsApp progress summaries for guardians',
    live: 'whatsapp_summaries',
  },
];

const SYMBOLS = { GHS: 'GH₵', NGN: '₦' };
export const formatPrice = (minor, currency) =>
  `${SYMBOLS[currency] || `${currency} `}${(minor / 100).toLocaleString('en', { maximumFractionDigits: 2 })}`;

// An excerpt of the real JHS Core Mathematics course page, with each lesson status.
const SAMPLE = [
  { n: 1, title: 'Introduction to Statistics', meta: 'Video · 8 min', status: 'passed', end: '80%' },
  { n: 2, title: 'Finding the Mode', meta: 'Video · 4 min', status: 'passed', end: '100%' },
  { n: 3, title: 'Finding the Mean', meta: 'Video · 5 min', status: 'due', end: 'Assignment due' },
  { n: 4, title: 'Measures of Central Tendency', meta: 'Video · 12 min', status: 'locked', end: 'Locked' },
  { n: 5, title: 'Drawing a Bar Graph', meta: 'Video · 9 min', status: 'locked', end: 'Locked' },
];

// The hero's phone shows an example pupil's course page.
const CourseExcerpt = () => (
  <figure className="landing__phone-screen landing__excerpt">
    <div className="landing__phone-band" aria-hidden="true" />
    <figcaption className="landing__excerpt-head">
      <span className="landing__excerpt-caption" data-testid="sample-caption">
        Example pupil
      </span>
      <strong>JHS Core Mathematics</strong>
      <span>2 of 9 lessons passed · pass mark 70%</span>
      <span className="landing__excerpt-track" aria-hidden="true">
        <span style={{ width: '22%' }} />
      </span>
    </figcaption>
    <ol className="landing__excerpt-rows">
      {SAMPLE.map((row) => (
        <li key={row.n} className={`landing__excerpt-row is-${row.status}`}>
          <span className="landing__excerpt-num" aria-hidden="true">
            {row.n}
          </span>
          <span className="landing__excerpt-main">
            <span className="landing__excerpt-title">{row.title}</span>
            <span className="landing__excerpt-meta">{row.meta}</span>
          </span>
          <span className="landing__excerpt-end">
            {row.status === 'passed' && <Check size={14} aria-hidden="true" />}
            {row.status === 'locked' && <Lock size={14} aria-hidden="true" />}
            {row.status === 'passed' && <span className="visually-hidden">Passed, </span>}
            {row.end}
          </span>
        </li>
      ))}
    </ol>
  </figure>
);

// Prices come from the licence constants on the server, never a copy here.
const PriceTable = ({ prices }) => {
  if (!prices)
    return (
      <p className="landing__prices-loading" role="status">
        Loading prices…
      </p>
    );
  const money = (minor) => (minor ? formatPrice(minor, prices.currency) : 'Ask us');
  return (
    <table className="landing__prices">
      <caption>Prices for schools</caption>
      <tbody>
        <tr>
          <th scope="row">Up to {prices.free_student_limit} pupils</th>
          <td>Free</td>
        </tr>
        <tr>
          <th scope="row">Per pupil, per term</th>
          <td>{money(prices.term_per_student_minor)}</td>
        </tr>
        <tr>
          <th scope="row">Per pupil, per year</th>
          <td>{money(prices.year_per_student_minor)}</td>
        </tr>
        {prices.first_term_free && (
          <tr>
            <th scope="row">Your first term</th>
            <td>Free</td>
          </tr>
        )}
        {prices.pupils_free && (
          <tr>
            <th scope="row">Pupils</th>
            <td>Always free</td>
          </tr>
        )}
      </tbody>
    </table>
  );
};

// What a signed-out visitor (or a hackathon judge) sees first: what
// Learning Hotspot is and who it's for, before being asked for anything.
const Landing = ({ onGetStarted, onRegisterSchool, onSignIn, onShowPrivacy }) => {
  const [prices, setPrices] = useState(null);
  const status = usePublicStatus();
  // Only once the server has said so: nothing is tagged while it's unknown.
  const comingSoon = (key) => Boolean(status) && !status[key];

  useEffect(() => {
    api
      .get('/api/payment/prices', { params: { country: 'GH' } })
      .then((r) => setPrices(r.data))
      .catch(() => setPrices(null));
  }, []);

  return (
    <div className="landing">
      <header className="landing__bar">
        <span className="landing__brand">
          <GhanaFlag size={22} /> Learning Hotspot
        </span>
        <nav className="landing__nav" aria-label="Landing">
          <a href="#how">How it works</a>
          <a href="#features">Features</a>
          <a href="#schools">For schools</a>
          <a href="#prices">Prices</a>
          <a href="/about">About us</a>
          <LanguageSwitcher />
          <button type="button" className="btn btn-secondary btn-sm" onClick={onSignIn}>
            Sign in
          </button>
          <button type="button" className="btn btn-primary btn-sm" onClick={onGetStarted}>
            Get started
          </button>
        </nav>
      </header>

      <main id="main-content">
        <section className="landing__hero">
          <div className="landing__hero-copy">
            <p className="landing__eyebrow">For primary, JHS &amp; SHS students across West Africa</p>
            <h1 className="landing__title">
              Learn it, prove&nbsp;it,
              <br />
              <span>move on.</span>
            </h1>
            <p className="landing__lede">
              Video courses, WASSCE practice with an AI tutor that checks its own maths
              {comingSoon('tutor_for_pupils') && (
                <>
                  {' '}
                  <Tag>Coming soon</Tag>
                </>
              )}
              , and flashcards - in English, Twi and Nigerian Pidgin.
            </p>
            <div className="landing__ctas">
              <button type="button" className="btn btn-primary btn-lg" onClick={onGetStarted}>
                Start learning <ArrowRight size={18} aria-hidden="true" />
              </button>
              <button type="button" className="btn btn-secondary btn-lg" onClick={onRegisterSchool}>
                I&apos;m a school
              </button>
            </div>
            <p className="landing__label">Built for five curricula</p>
            <ul className="landing__countries">
              {COUNTRIES.map(({ code, name, Flag }) => {
                const availability = countryAvailability(countryStatus(status, code));
                return (
                  <li key={code} data-testid={`country-${code}`}>
                    <Flag size={20} /> {name}
                    {availability && <Tag tone={availability === 'Available' ? 'live' : 'soon'}>{availability}</Tag>}
                  </li>
                );
              })}
            </ul>
          </div>

          <div className="landing__phone">
            <CourseExcerpt />
          </div>
        </section>

        <section id="how" className="landing__band">
          <div className="landing__inner">
            <h2 className="landing__h2">How it works</h2>
            <ol className="landing__steps">
              {STEPS.map((step, i) => (
                <li key={step.title}>
                  <span className="landing__step-num">{i + 1}</span>
                  <h3>{step.title}</h3>
                  <p>{step.body}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section id="features" className="landing__inner landing__section">
          <h2 className="landing__h2">Everything a student needs, in one place</h2>
          <div className="landing__features">
            {FEATURES.map(({ icon: Icon, tint, title, body, live, tagAfter }) => {
              const soon = live && comingSoon(live);
              return (
                <article key={title} className="card">
                  <span className={`landing__tile landing__tile--${tint}`}>
                    <Icon size={24} aria-hidden="true" />
                  </span>
                  <h3>
                    {title}
                    {soon && !tagAfter && (
                      <>
                        {' '}
                        <Tag>Coming soon</Tag>
                      </>
                    )}
                  </h3>
                  {soon && tagAfter ? (
                    <p>
                      {tagAfter} <Tag>Coming soon</Tag>
                      {body.slice(tagAfter.length)}
                    </p>
                  ) : (
                    <p>{body}</p>
                  )}
                </article>
              );
            })}
          </div>
        </section>

        <section className="landing__languages">
          <div className="landing__inner landing__languages-inner">
            <div>
              <h2>Learn in the language you think in</h2>
              <p>
                Switch the app and the AI tutor between English, Twi and Nigerian Pidgin. Read-aloud, larger text and a
                dyslexia-friendly font are one tap away.
              </p>
              {lessonsOnlyInEnglish(status) && (
                <p className="landing__languages-note">
                  <Tag tone="light">Lessons in English for now</Tag>
                </p>
              )}
            </div>
            <ul>
              <li>English</li>
              <li className="is-accent">Twi</li>
              <li>Pidgin</li>
            </ul>
          </div>
        </section>

        <section id="schools" className="landing__inner landing__section">
          <div className="card landing__schools">
            <div>
              <p className="landing__eyebrow landing__eyebrow--plain">For schools</p>
              <h2>Bring Learning Hotspot to your classrooms</h2>
              <p>
                Students join with your school&apos;s code. You see every class&apos;s course completion and quiz
                results, and parents get progress updates.
              </p>
            </div>
            <button type="button" className="btn btn-primary btn-lg" onClick={onRegisterSchool}>
              Create a school account
            </button>
          </div>
          <div id="prices" className="card landing__prices-card">
            <h2 className="landing__h2">Prices</h2>
            <PriceTable prices={prices} />
          </div>
        </section>
      </main>

      <footer className="landing__footer">
        <span>
          © 2026 Learning Hotspot · Powered by Zziem Technologies
          <br />
          {BUSINESS.tradingName} · {BUSINESS.location} ·{' '}
          <a href={`tel:${BUSINESS.phone.replace(/\s+/g, '')}`}>{BUSINESS.phone}</a>
        </span>
        <nav aria-label="Policies" className="landing__policies">
          <a className="btn btn-ghost btn-sm" href="/about">
            About Us
          </a>
          <a className="btn btn-ghost btn-sm" href="/terms">
            Terms
          </a>
          <a className="btn btn-ghost btn-sm" href="/refunds">
            Refunds
          </a>
          <a className="btn btn-ghost btn-sm" href="/contact">
            Contact
          </a>
          <button type="button" className="btn btn-ghost btn-sm" onClick={onShowPrivacy}>
            Privacy Policy
          </button>
        </nav>
      </footer>
    </div>
  );
};

export default Landing;
