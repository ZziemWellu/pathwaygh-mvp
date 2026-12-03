import React from 'react';
import { BUSINESS } from '../../constants/business';
import { TEAM } from '../../constants/team';
import LegalPage, { P, Section } from '../legal/LegalPage';

// Every statement here describes something the platform really does. Keep it
// that way when editing: parents and schools decide on the strength of it.
const VALUES = [
  {
    title: 'Every student, whatever they can pay',
    body: 'Learning is free for students, always. Schools pay for the extra tools they use, so no child is shut out by cost.',
  },
  {
    title: 'Children are safe here',
    body: 'A parent or guardian confirms each student account. We never sell personal data, and we don\'t keep signed-in data on shared phones.',
  },
  {
    title: 'Honest about what we offer',
    body: 'Our questions are practice in the style of the BECE and WASSCE, not official past papers, and we say so. Calculated answers are checked automatically, and written questions are reviewed by teachers before students see them.',
  },
  {
    title: 'Made for here',
    body: 'Built around the syllabuses of Ghana, Nigeria, Sierra Leone, Liberia and The Gambia, with Twi and Nigerian Pidgin, and practice by text message for families without smartphones.',
  },
  {
    title: 'Learning that lasts',
    body: 'We help students understand, not just memorise: hints before answers, and practice that keeps coming back to what each student finds hard.',
  },
];

const APPROACH = [
  {
    title: 'Follow the syllabus',
    body: 'Lessons and practice match each country\'s curriculum and each student\'s level, from primary through JHS to SHS.',
  },
  {
    title: 'Practise little and often',
    body: 'Short quizzes adapt to each student, giving more practice on the topics they find hardest, with a worked answer for every question.',
  },
  {
    title: 'A tutor that teaches',
    body: 'The AI tutor gives hints before answers and checks its own maths with a calculator, so students learn to solve problems themselves.',
  },
  {
    title: 'Schools and parents in the loop',
    body: 'Teachers see each class\'s progress, schools can create logins for pupils without email, and parents can get regular progress updates.',
  },
];

// Rows with dividers, not a grid of cards.
const Rows = ({ items }) => (
  <ul className="rows">
    {items.map(({ title, body }) => (
      <li key={title} className="about-row">
        <h3 className="about-row__title">{title}</h3>
        <p className="muted">{body}</p>
      </li>
    ))}
  </ul>
);

const initials = (name) => name.split(' ').map((part) => part[0]).join('').slice(0, 2).toUpperCase();

const AboutPage = ({ onBack }) => (
  <LegalPage title="About us" subtitle={`${BUSINESS.tradingName} · ${BUSINESS.location}`} onBack={onBack}>
    <Section title="Who we are">
      <P>
        {BUSINESS.tradingName} is an online learning platform for primary, JHS and SHS students in West Africa. We help
        students learn their syllabus and practise for their exams, and we help
        schools and parents support them.
      </P>
    </Section>

    <Section title="What we stand for">
      <Rows items={VALUES} />
    </Section>

    <Section title="Our team">
      <ul className="rows">
        {TEAM.map((person) => (
          <li key={person.name} className="about-row about-person">
            {person.photo ? (
              <img src={person.photo} alt="" width="56" height="56" className="about-person__photo" />
            ) : (
              <span aria-hidden="true" className="about-person__photo initials">{initials(person.name)}</span>
            )}
            <div>
              <h3 className="about-row__title">{person.name}</h3>
              <p className="muted small">{person.role}</p>
              <p className="muted">{person.bio}</p>
            </div>
          </li>
        ))}
      </ul>
    </Section>

    <Section title="How we teach">
      <Rows items={APPROACH} />
    </Section>

    <Section title="Get in touch">
      <P>
        Email{' '}
        <a href={`mailto:${BUSINESS.email}`}>{BUSINESS.email}</a>
        {' '}or call {BUSINESS.phone}. Schools can create an account from the home page.
      </P>
    </Section>
  </LegalPage>
);

export default AboutPage;
