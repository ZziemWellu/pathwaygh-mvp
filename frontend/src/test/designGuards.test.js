import { readdirSync, readFileSync, statSync } from 'node:fs';
import { extname, join, resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { getNavItems } from '../components/common/navItems';

const t = (key) => key;
const ids = (user) => getNavItems(user, t).map((item) => item.id);

const sourceFiles = (dir) =>
  readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return sourceFiles(path);
    return ['.jsx', '.js', '.css'].includes(extname(name)) && !name.includes('.test.') ? [path] : [];
  });

const remOf = (text) => parseFloat(text);

describe('text sizes', () => {
  const files = sourceFiles(resolve(process.cwd(), 'src'));
  const contents = files.map((file) => [file, readFileSync(file, 'utf8')]);

  it('are never fixed in pixels, so the text-size setting and phone settings can scale them', () => {
    const fixed = contents.flatMap(([file, text]) =>
      (text.match(/fontSize: *['"]\d+(\.\d+)?px|font-size: *\d+(\.\d+)?px/g) || []).map((match) => `${file}: ${match}`),
    );
    expect(fixed).toEqual([]);
  });

  it('never go below 13px at the normal setting', () => {
    const small = contents.flatMap(([file, text]) =>
      [...text.matchAll(/(?:fontSize: *['"]|font-size: *)(\d*\.?\d+)rem/g)]
        .filter((match) => remOf(match[1]) * 16 < 13)
        .map((match) => `${file}: ${match[0]}`),
    );
    expect(small).toEqual([]);
  });
});

describe('certificates', () => {
  it('are not mentioned anywhere in the app', () => {
    const mentions = sourceFiles(resolve(process.cwd(), 'src')).concat(
      [resolve(process.cwd(), 'public/manifest.json'), resolve(process.cwd(), 'index.html')],
    ).filter((file) => /certif/i.test(readFileSync(file, 'utf8')));
    expect(mentions).toEqual([]);
  });
});

describe('menu', () => {
  it('is Home, Learn, Practice, Flashcards, Progress for pupils, with Profile reached from the name', () => {
    expect(ids({ level: 'shs', country: 'GH' })).toEqual(['home', 'learn', 'practice', 'flashcards', 'progress']);
    expect(ids({ level: 'primary', country: 'GH' })).toEqual(['home', 'learn', 'practice', 'flashcards', 'progress']);
  });

  it('puts all five learning pages on the phone bar, with staff tools under More', () => {
    const items = getNavItems({ is_admin: true, is_school_admin: true }, t);
    expect(items.filter((item) => item.primary).map((item) => item.id)).toEqual(['home', 'learn', 'practice', 'flashcards', 'progress']);
    expect(items.filter((item) => !item.primary).map((item) => item.id)).toEqual(['admin', 'content', 'school-admin']);
  });

  it('gives contributors Content tools only', () => {
    expect(ids({ is_contributor: true })).toEqual(['home', 'learn', 'practice', 'flashcards', 'progress', 'content']);
  });
});

describe('learning-only', () => {
  const removed = [/\/explore/, /\/school-choice/, /\/community\b/, /['"`]\/plan['"`/]/, /\/impact\b/, /\/api\/qa\b/, /career[- ]match/i];
  const files = sourceFiles(resolve(process.cwd(), 'src')).filter((file) => !file.endsWith('removedPaths.js'));

  it('has no link, route or API call to a removed feature', () => {
    const hits = files.flatMap((file) => {
      const text = readFileSync(file, 'utf8');
      return removed.filter((pattern) => pattern.test(text)).map((pattern) => `${file}: ${pattern}`);
    });
    expect(hits).toEqual([]);
  });

  it('keeps careers and Explore out of the page title, search description and installed app', () => {
    const hits = ['index.html', 'public/manifest.json']
      .filter((file) => /career|\/explore/i.test(readFileSync(resolve(process.cwd(), file), 'utf8')));
    expect(hits).toEqual([]);
  });

  it('has no floating AI tutor button', () => {
    const hits = files.filter((file) => /ai-chat-fab|OPEN_TUTOR_EVENT/.test(readFileSync(file, 'utf8')));
    expect(hits).toEqual([]);
  });
});
