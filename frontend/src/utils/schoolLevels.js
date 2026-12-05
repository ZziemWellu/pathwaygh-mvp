// What each country calls its school levels. The platform stores one set of
// levels (primary, jhs, shs) everywhere; Nigeria and Sierra Leone call the
// same classes JSS and SSS (Junior and Senior Secondary School).
const SECONDARY = {
  NG: { jhs: ['JSS', 'Junior Secondary School'], shs: ['SSS', 'Senior Secondary School'] },
  SL: { jhs: ['JSS', 'Junior Secondary School'], shs: ['SSS', 'Senior Secondary School'] },
};
const DEFAULT = { jhs: ['JHS', 'Junior High School'], shs: ['SHS', 'Senior High School'] };

const names = (level, country) => (SECONDARY[country] || DEFAULT)[level];

// "JSS" on a Nigerian course card, "JHS" on a Ghanaian one, "PRIMARY" for primary.
export const levelShort = (level, country) => (level ? names(level, country)?.[0] || level.toUpperCase() : '');

// The sign-up option, e.g. "JSS (Junior Secondary School)". Null means keep
// the translated default text.
export const levelOption = (level, country) => {
  if (!SECONDARY[country]) return null;
  const [short, long] = names(level, country) || [];
  return short ? `${short} (${long})` : null;
};

// The classes a pupil can pick for a level, e.g. JSS 1-3 in Nigeria.
export const classesFor = (level, country) => {
  if (level === 'primary') return [1, 2, 3, 4, 5, 6].map((n) => `Primary ${n}`);
  const short = levelShort(level, country);
  return short ? [1, 2, 3].map((n) => `${short} ${n}`) : [];
};
