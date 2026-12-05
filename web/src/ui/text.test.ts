import { describe, expect, test } from 'vitest';
import { ELLIPSIS, fitPath, graphemes, MIN_PATH_CHARS, visible } from './text';

// Hidden characters are built from code points so this file holds none itself.
const cp = (n: number) => String.fromCodePoint(n);

describe('visible', () => {
  test('control, bidirectional and zero-width characters become visible escapes', () => {
    expect(visible('a\nb\tc\rd')).toBe('a\\nb\\tc\\rd');
    expect(visible(`x${cp(0x1b)}[31m`)).toBe('x\\u{001B}[31m');
    expect(visible(`evil${cp(0x202e)}yp.exe`)).toBe('evil\\u{202E}yp.exe');
    expect(visible(`a${cp(0x200b)}b${cp(0xfeff)}`)).toBe('a\\u{200B}b\\u{FEFF}');
    expect(visible(`del${cp(0x7f)}`)).toBe('del\\u{007F}');
  });

  test('ordinary text, right-to-left letters and emoji sequences are kept', () => {
    const family = [0x1f468, 0x200d, 0x1f469, 0x200d, 0x1f467].map(cp).join('');
    const hebrew = [0x05e9, 0x05dc, 0x05d5, 0x05dd].map(cp).join('');
    expect(visible(`src/${hebrew}/${family}.py`)).toBe(`src/${hebrew}/${family}.py`);
    expect(visible('<b>&amp;</b>')).toBe('<b>&amp;</b>');
  });
});

describe('fitPath', () => {
  test('without a budget, or within it, nothing is cut', () => {
    expect(fitPath('src/prscope/reporting/graph.py')).toEqual({
      dir: 'src/prscope/reporting/',
      base: 'graph.py',
      truncated: false,
    });
    expect(fitPath('graph.py', 8)).toEqual({ dir: '', base: 'graph.py', truncated: false });
  });

  test('cuts the middle of the directory and keeps the whole file name', () => {
    const parts = fitPath('src/prscope/analysis/very_long_package_name/report_schema.py', 36);
    expect(parts.base).toBe('report_schema.py');
    expect(parts.dir.startsWith('src/prscope/')).toBe(true);
    expect(parts.dir.endsWith('/')).toBe(true);
    expect(parts.dir).toContain(ELLIPSIS);
    expect(graphemes(parts.dir + parts.base)).toHaveLength(36);
  });

  test('a file name longer than the budget keeps its start and its extension', () => {
    const parts = fitPath(`pkg/${'a'.repeat(60)}_final.py`, 20);
    expect(parts.dir).toBe(`${ELLIPSIS}/`);
    expect(parts.base.endsWith('_final.py')).toBe(true);
    expect(graphemes(parts.dir + parts.base)).toHaveLength(20);
  });

  test('a 400-character path fits any budget and never goes below the minimum', () => {
    const path = Array.from({ length: 45 }, (_, i) => `segment${i}`).join('/') + '/x.py';
    expect(path.length).toBeGreaterThanOrEqual(400);
    for (const max of [1, MIN_PATH_CHARS, 12, 40, 80]) {
      const parts = fitPath(path, max);
      const shown = graphemes(parts.dir + parts.base).length;
      expect(shown).toBeLessThanOrEqual(Math.max(MIN_PATH_CHARS, max));
      expect(parts.base.endsWith('x.py')).toBe(true);
      expect(parts.truncated).toBe(true);
    }
  });

  test('a path of only dots and a grapheme cluster are never split', () => {
    expect(fitPath('......', 40)).toEqual({ dir: '', base: '......', truncated: false });
    const flag = [0x1f3f3, 0xfe0f, 0x200d, 0x1f308].map(cp).join('');
    const parts = fitPath(`${flag.repeat(30)}.py`, 10);
    expect(graphemes(parts.base).every((g) => g === flag || !g.includes(cp(0x200d)))).toBe(true);
  });
});
