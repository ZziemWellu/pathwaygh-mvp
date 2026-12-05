import { describe, expect, it } from 'vitest';
import { classesFor, levelOption, levelShort } from './schoolLevels';

describe('school level names', () => {
  it('says JSS and SSS in Nigeria and Sierra Leone, JHS and SHS elsewhere', () => {
    expect(levelShort('jhs', 'NG')).toBe('JSS');
    expect(levelShort('shs', 'SL')).toBe('SSS');
    expect(levelShort('jhs', 'GH')).toBe('JHS');
    expect(levelShort('shs', undefined)).toBe('SHS');
    expect(levelShort('primary', 'NG')).toBe('PRIMARY');
    expect(levelShort(null, 'NG')).toBe('');
  });

  it('lists the classes a pupil can pick', () => {
    expect(classesFor('jhs', 'NG')).toEqual(['JSS 1', 'JSS 2', 'JSS 3']);
    expect(classesFor('shs', 'GH')).toEqual(['SHS 1', 'SHS 2', 'SHS 3']);
    expect(classesFor('primary', 'NG')).toHaveLength(6);
  });

  it('only overrides the sign-up option where the name differs', () => {
    expect(levelOption('jhs', 'NG')).toBe('JSS (Junior Secondary School)');
    expect(levelOption('jhs', 'GH')).toBeNull();
    expect(levelOption('primary', 'NG')).toBeNull();
  });
});
