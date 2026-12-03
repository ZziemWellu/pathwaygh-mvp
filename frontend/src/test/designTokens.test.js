// The design tokens from issue #106 are the only colours in the app, and the
// kente band appears exactly once: as the 4px stripe at the top of every page.
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { extname, join, relative, resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

const ROOT = process.cwd();
const SRC = resolve(ROOT, 'src');
const GLOBALS = resolve(SRC, 'styles/globals.css');

const TOKENS = {
  '--ink': '#17201B',
  '--muted': '#56605A',
  '--subtle': '#6B726E',
  '--locked': '#4F5652',
  '--locked-bg': '#EEF0ED',
  '--line': '#E3E6E2',
  '--input-line': '#D5DAD6',
  '--surface': '#F5F6F3',
  '--page': '#FFFFFF',
  '--action': '#1D6B43',
  '--action-hover': '#14502F',
  '--action-tint': '#E8F2EC',
  '--action-tint-strong': '#D3E8DB',
  '--action-row': '#F1F7F3',
  '--not-passed': '#8A4100',
};
const KENTE = 'repeating-linear-gradient(90deg, #C8102E 0 18px, #E0A100 18px 36px, #1D6B43 36px 54px, #17201B 54px 60px)';

const sourceFiles = (dir) =>
  readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return sourceFiles(path);
    return ['.jsx', '.js', '.css'].includes(extname(name)) && !name.includes('.test.') && !path.includes('/test/') ? [path] : [];
  });

const files = sourceFiles(SRC).map((file) => [relative(ROOT, file), readFileSync(file, 'utf8')]);
const globals = readFileSync(GLOBALS, 'utf8');
// Comments may name colours; only code counts.
const code = (text) => text.replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|[^:'"])\/\/.*$/gm, '$1');

const HEX = /#[0-9a-fA-F]{3,8}\b|%23[0-9a-fA-F]{3,6}\b/g;
const RGB = /\b(?:rgb|rgba|hsl|hsla)\([^)]*\)/g;
// The ink colour, see-through, is allowed for the backdrop behind a sheet.
const INK_SHADE = /^rgba\(23, 32, 27, 0?\.\d+\)$/;
const NAMED = /\b(?:color|background(?:-color)?|fill|stroke|border(?:-[a-z]+)?|outline)\s*[:=]\s*['"{ ]*(?:[^'";]* )?(white|black|red|green|blue|gray|grey|orange|gold|yellow|purple|pink)\b/gi;

describe('colour tokens', () => {
  it('exist as CSS variables with exactly the approved values', () => {
    for (const [name, hex] of Object.entries(TOKENS)) {
      const match = globals.match(new RegExp(`${name}:\\s*(#[0-9a-fA-F]{6})\\s*;`));
      expect(match?.[1]?.toUpperCase(), name).toBe(hex);
    }
  });

  it('are the only colours written anywhere in the app', () => {
    const allowed = new Set(Object.values(TOKENS).concat(['#C8102E', '#E0A100']).map((hex) => hex.toUpperCase()));
    const found = files.flatMap(([file, text]) => {
      const body = code(file.endsWith('styles/globals.css') ? text.replace(KENTE, '') : text);
      const hexes = (body.match(HEX) || []).map((hex) => hex.replace('%23', '#').toUpperCase());
      const outside = file.endsWith('styles/globals.css')
        ? hexes.filter((hex) => !allowed.has(hex) || hex === '#C8102E' || hex === '#E0A100')
        : hexes;
      const rgb = (body.match(RGB) || []).filter((value) => !INK_SHADE.test(value));
      const named = [...body.matchAll(NAMED)].map((m) => m[0]);
      return [...outside, ...rgb, ...named].map((value) => `${file}: ${value}`);
    });
    // globals.css defines each token once; nothing else names a colour.
    const definitions = files
      .filter(([file]) => !file.endsWith('styles/globals.css'))
      .flatMap(([file, text]) => (code(text).match(HEX) || []).map((hex) => `${file}: ${hex}`));
    expect(found).toEqual([]);
    expect(definitions).toEqual([]);
  });

  it('are the only variables components use', () => {
    const defined = new Set([...globals.matchAll(/(--[a-z0-9-]+)\s*:/g)].map((m) => m[1]));
    const unknown = files.flatMap(([file, text]) =>
      [...text.matchAll(/var\((--[a-z0-9-]+)/g)].filter((m) => !defined.has(m[1])).map((m) => `${file}: ${m[1]}`),
    );
    expect(unknown).toEqual([]);
  });

  it('keep the public pages and app icon on the same palette', () => {
    for (const file of ['index.html', 'public/manifest.json', 'public/offline.html']) {
      const text = readFileSync(resolve(ROOT, file), 'utf8');
      const colours = (text.match(HEX) || []).map((hex) => hex.toUpperCase());
      const allowed = new Set(Object.values(TOKENS));
      expect(colours.filter((hex) => !allowed.has(hex)), file).toEqual([]);
    }
  });
});

describe('kente band', () => {
  it('is defined once, with the approved stripes', () => {
    expect(globals.split(KENTE).length - 1).toBe(1);
  });

  it('is drawn exactly once: the 4px stripe at the top of the page', () => {
    const uses = files.flatMap(([file, text]) =>
      [...code(text).matchAll(/var\(--kente-band\)/g)].map(() => file),
    );
    expect(uses).toEqual(['src/styles/globals.css']);
    expect(code(globals)).toMatch(/body::before\s*\{[^}]*height:\s*4px;[^}]*background:\s*var\(--kente-band\);/);
  });

  it('is not drawn under headers, cards or sections', () => {
    const stripes = files.filter(([, text]) => /kente/i.test(code(text)) && !/var\(--kente-band\)|--kente-band:/.test(code(text)));
    expect(stripes.map(([file]) => file)).toEqual([]);
  });
});
