// Text from a report is untrusted (CLAUDE.md HC2). Components render it as text only (Svelte
// escapes it); these helpers make invisible or direction-changing characters visible, and
// shorten long paths in the middle, where paths differ.

const NAMED: Readonly<Record<string, string>> = { '\n': '\\n', '\r': '\\r', '\t': '\\t' };

/**
 * C0 and C1 controls, DEL, bidirectional controls, and zero-width or separator characters that
 * could hide or reorder text. ZWJ and ZWNJ stay: scripts and emoji sequences need them.
 */
const HIDDEN =
  // eslint-disable-next-line no-control-regex -- matching control characters is the point
  /[\u0000-\u001f\u007f-\u009f\u061c\u200b\u200e\u200f\u2028-\u202e\u2060-\u2069\ufeff]/gu;

/** Each hidden character becomes a visible escape: `\n`, `\t`, `\u{202E}`. */
export function visible(text: string): string {
  return text.replace(
    HIDDEN,
    (ch) =>
      NAMED[ch] ?? `\\u{${(ch.codePointAt(0) ?? 0).toString(16).toUpperCase().padStart(4, '0')}}`,
  );
}

const segmenter = new Intl.Segmenter('en', { granularity: 'grapheme' });

/** User-perceived characters, so a cut never splits an emoji or a combining mark. */
export function graphemes(text: string): string[] {
  return Array.from(segmenter.segment(text), (s) => s.segment);
}

export const ELLIPSIS = '\u2026';

export interface PathParts {
  /** The directory part, ending in "/" when there is one. */
  dir: string;
  /** The file name. */
  base: string;
  truncated: boolean;
}

/** The smallest budget a path keeps: two characters, the ellipsis, and two more. */
export const MIN_PATH_CHARS = 5;

function cutMiddle(chars: string[], keep: number, tail: number): string {
  if (chars.length <= keep) return chars.join('');
  const end = Math.min(tail, keep - 2);
  const start = keep - 1 - end;
  return chars.slice(0, start).join('') + ELLIPSIS + chars.slice(chars.length - end).join('');
}

/**
 * Splits a (visible) path into directory and file name and fits it into `max` characters by
 * cutting the middle: the start of the directory and the whole file name are kept first, as
 * the handoff draws it ("src/prscope/analy…e/report_schema.py"). Without `max`, nothing is cut.
 */
export function fitPath(path: string, max?: number): PathParts {
  const slash = path.lastIndexOf('/');
  const dir = slash >= 0 ? path.slice(0, slash + 1) : '';
  const base = slash >= 0 ? path.slice(slash + 1) : path;
  const dirChars = graphemes(dir);
  const baseChars = graphemes(base);
  if (max === undefined || dirChars.length + baseChars.length <= max) {
    return { dir, base, truncated: false };
  }
  const budget = Math.max(MIN_PATH_CHARS, Math.floor(max));
  const forDir = budget - baseChars.length;
  if (forDir >= MIN_PATH_CHARS) {
    return {
      dir: cutMiddle(dirChars, forDir, Math.floor((forDir - 1) / 3)),
      base,
      truncated: true,
    };
  }
  // The file name alone is too long: keep a cut directory marker and the name's end (its
  // extension), which is where file names differ.
  const marker = dirChars.length > 0 ? ELLIPSIS + '/' : '';
  const room = budget - graphemes(marker).length;
  if (baseChars.length <= room) return { dir: marker, base, truncated: true };
  // Too little room for the marker as well: the file name alone, cut if it must be.
  const [dirShown, keep] = room >= MIN_PATH_CHARS ? [marker, room] : ['', budget];
  return {
    dir: dirShown,
    base: cutMiddle(baseChars, keep, Math.ceil((keep - 1) / 2)),
    truncated: true,
  };
}

/** One en-US formatter for every count: toLocaleString builds a new one per call, which
 *  cost 75 ms of the 2,000-module load at 4x CPU (C13.2); the digits are the same. */
const EN_US = new Intl.NumberFormat('en-US');

/** "1 module", "1,240 modules": a count and its noun, the count in en-US digits. */
export const plural = (n: number, one: string, many: string): string =>
  `${EN_US.format(n)} ${n === 1 ? one : many}`;

/** Code-point order, the explorer's one order for paths and names (HC4). */
export const byCodePoint = (a: string, b: string): number => (a < b ? -1 : a > b ? 1 : 0);

/** The last two parts of a path ("model/report.py"), as the plot labels a mark. */
export const shortPath = (path: string): string => path.split('/').slice(-2).join('/');
