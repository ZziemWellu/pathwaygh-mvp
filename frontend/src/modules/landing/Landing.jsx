import React, { useEffect, useState } from 'react';
import { Check, Lock } from 'lucide-react';
import api from '../../services/api';
import { BUSINESS } from '../../constants/business';
import LanguageSwitcher from '../../components/LanguageSwitcher';
import './Landing.css';

const SYMBOLS = { GHS: 'GH₵', NGN: '₦' };
export const formatPrice = (minor, currency) => `${SYMBOLS[currency] || `${currency} `}${(minor / 100).toLocaleString('en', { maximumFractionDigits: 2 })}`;

// An excerpt of the real JHS Core Mathematics course page, with each lesson status.
const SAMPLE = [
  { n: 1, title: 'Introduction to Statistics', meta: 'Video · 8 min', status: 'passed', end: '80%' },
  { n: 2, title: 'Finding the Mode', meta: 'Video · 4 min', status: 'passed', end: '100%' },
  { n: 3, title: 'Finding the Mean', meta: 'Video · 5 min', status: 'due', end: 'Assignment due' },
  { n: 4, title: 'Measures of Central Tendency', meta: 'Video · 12 min', status: 'locked', end: 'Locked' },
  { n: 5, title: 'Drawing a Bar Graph', meta: 'Video · 9 min', status: 'locked', end: 'Locked' },
];

const STEPS = [
  { title: 'Learn it', body: 'Watch a short video or read the lesson. Each one teaches one idea, with worked examples.' },
  { title: 'Prove it', body: 'Answer 10 questions. Score 70% or more to pass. If you miss some, read how to solve them and try new questions.' },
  { title: 'Move on', body: 'Passing opens the next lesson. Your teacher sees who is stuck and can help.' },
];

const CourseExcerpt = () => (
  <figure className="landing__excerpt">
    <figcaption className="landing__excerpt-head">
      <span className="subtle small" data-testid="sample-caption">Example pupil</span>
      <span className="strong">JHS Core Mathematics</span>
      <span className="muted small">2 of 9 lessons passed · pass mark 70%</span>
      <span className="bar" style={{ display: 'block', marginTop: '8px' }}><span className="bar__fill" style={{ display: 'block', width: '22%' }} /></span>
    </figcaption>
    <ol className="rows">
      {SAMPLE.map((row) => (
        <li key={row.n} className={row.status === 'due' ? 'is-current-row landing__excerpt-row' : 'landing__excerpt-row'}>
          <span className={`dot ${row.status === 'passed' ? 'dot--passed' : row.status === 'locked' ? 'dot--locked' : 'dot--current'}`} aria-hidden="true">{row.n}</span>
          <span className="row__main">
            <span className="row__title">{row.title}</span>
            <span className="row__meta">{row.meta}</span>
          </span>
          <span className={`row__end ${row.status === 'passed' ? 'text-action strong' : row.status === 'due' ? 'text-not-passed' : 'locked-text'}`}>
            {row.status === 'passed' && <Check size={16} className="icon-inline" aria-hidden="true" />}
            {row.status === 'locked' && <Lock size={16} className="icon-inline" aria-hidden="true" />}
            {row.status === 'passed' && <span className="visually-hidden">Passed, </span>} {row.end}
          </span>
        </li>
      ))}
    </ol>
  </figure>
);

const PriceTable = ({ prices }) => {
  if (!prices) return <p className="muted" role="status">Loading prices…</p>;
  const money = (minor) => (minor ? formatPrice(minor, prices.currency) : 'Ask us');
  return (
    <div className="table-wrap">
      <table className="table">
        <caption className="visually-hidden">Prices for schools</caption>
        <tbody>
          <tr><th scope="row">Up to {prices.free_student_limit} pupils</th><td>Free</td></tr>
          <tr><th scope="row">Per pupil, per term</th><td>{money(prices.term_per_student_minor)}</td></tr>
          <tr><th scope="row">Per pupil, per year</th><td>{money(prices.year_per_student_minor)}</td></tr>
          {prices.first_term_free && <tr><th scope="row">Your first term</th><td>Free</td></tr>}
          {prices.pupils_free && <tr><th scope="row">Pupils</th><td>Always free</td></tr>}
        </tbody>
      </table>
    </div>
  );
};

// What a signed-out visitor sees first: what Learning Hotspot does and who
// it is for, before being asked for anything.
const Landing = ({ onGetStarted, onRegisterSchool, onSignIn, onShowPrivacy }) => {
  const [prices, setPrices] = useState(null);

  useEffect(() => {
    // Prices come from the licence constants on the server, never a copy here.
    api.get('/api/payment/prices', { params: { country: 'GH' } }).then((r) => setPrices(r.data)).catch(() => setPrices(null));
  }, []);

  return (
    <div className="landing">
      <header className="app-header landing__bar">
        <a className="app-header__brand" href="/">Learning Hotspot</a>
        <nav className="landing__nav" aria-label="Landing">
          <a href="#how">How it works</a>
          <a href="#schools">For schools</a>
          <a href="#prices">Prices</a>
        </nav>
        <button type="button" className="btn btn-secondary btn-sm" onClick={onSignIn}>Sign in</button>
      </header>

      <main id="main-content">
        <section className="landing__hero landing__inner">
          <div className="landing__hero-copy">
            <h1 className="landing__title">Short lessons and assignments for BECE and WASSCE, set by your school.</h1>
            <p className="landing__lede">
              Each lesson ends with 10 questions. Score 70% or more and the next lesson opens. Teachers see who is
              stuck, and can help them before they fall behind.
            </p>
            <div className="landing__ctas">
              <button type="button" className="btn btn-primary btn-lg" onClick={onSignIn}>Pupils: sign in</button>
              <button type="button" className="btn btn-secondary btn-lg" onClick={onRegisterSchool}>Set up my school</button>
            </div>
            <p className="subtle small">Free for pupils. Courses for JHS and SHS, in English.</p>
            <p className="small" style={{ marginTop: '4px' }}>
              <button type="button" className="link-button" onClick={onGetStarted}>New pupil? Create an account</button>
            </p>
          </div>
          <CourseExcerpt />
        </section>

        <section id="how" className="landing__section landing__inner" aria-labelledby="how-title">
          <h2 id="how-title">How a lesson works</h2>
          <ol className="landing__steps">
            {STEPS.map((step, i) => (
              <li key={step.title}>
                <span className="landing__step-num">{i + 1}</span>
                <h3>{step.title}</h3>
                <p className="muted">{step.body}</p>
              </li>
            ))}
          </ol>
        </section>

        <section id="schools" className="landing__section landing__inner landing__schools" aria-labelledby="schools-title">
          <div>
            <h2 id="schools-title">For schools</h2>
            <ul className="landing__list">
              <li>Pupils join with your school&apos;s code, or you make logins for pupils with no email.</li>
              <li>See each pupil&apos;s best score on every lesson, and who is stuck.</li>
              <li>Unlock the next lesson for a pupil, with a reason that is kept.</li>
              <li>Turn the AI tutor on or off, and see what it was asked.</li>
              <li>Download your class progress as a spreadsheet.</li>
            </ul>
            <div className="button-row">
              <button type="button" className="btn btn-primary" onClick={onRegisterSchool}>Set up my school</button>
            </div>
          </div>
          <div id="prices">
            <h2 className="landing__h3">Prices</h2>
            <PriceTable prices={prices} />
          </div>
        </section>
      </main>

      <footer className="app-footer landing__footer">
        <span>
          {BUSINESS.tradingName} · {BUSINESS.location} · <a href={`tel:${BUSINESS.phone.replace(/\s+/g, '')}`}>{BUSINESS.phone}</a>
        </span>
        <nav aria-label="Policies">
          <a href="/about">About</a>
          <a href="/terms">Terms</a>
          <a href="/refunds">Refunds</a>
          <button type="button" className="link-button" onClick={onShowPrivacy}>Privacy</button>
          <a href="/contact">Contact</a>
        </nav>
        <LanguageSwitcher />
      </footer>
    </div>
  );
};

export default Landing;
