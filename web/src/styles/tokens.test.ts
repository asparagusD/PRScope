// @vitest-environment node
// The Soundings tokens (design/HANDOFF_SUMMARY.md §1, ADR-0035): handoff parity, both themes,
// WCAG AA contrast, and a basis grammar carried by pattern, not colour.
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, test } from 'vitest';
import {
  NIGHT_ATTR,
  NIGHT_MEDIA,
  ROOT,
  block,
  contrast,
  resolve,
  theme,
  tokensCss,
} from '../../tests/support/tokens';

interface Handoff {
  colour: Record<'day' | 'night', Record<string, { value: string }>> & {
    shadow: Record<string, string>;
    scrim: Record<string, string>;
  };
  space_px: number[];
  radius_px: Record<string, number>;
  type: { scale_px: Record<string, { size: number; line: number }> };
  motion: Record<string, { ms: number; easing: string }>;
  marks: {
    stroke_px: number;
    conditional: { dasharray: string };
    heuristic: { dasharray: string; width_px: number };
  };
}

const handoff = JSON.parse(
  readFileSync(
    fileURLToPath(new URL('../../../design/handoff/cd1.2-tokens.json', import.meta.url)),
    'utf8',
  ),
) as Handoff;

// The primitives carry T01's names verbatim (CRITIQUE-1 finding 16): handoff key k is --p-k.
const COLOURS = [
  'ground',
  'raised',
  'ink',
  'ink2',
  'ink3',
  'ink4',
  'rule',
  'd1',
  'd2',
  'd3',
  'd4',
  'mag',
  'magwash',
] as const;

describe('tokens.css matches the handoff', () => {
  for (const name of ['day', 'night'] as const) {
    test(`${name} colour table`, () => {
      const props = theme(name);
      for (const key of COLOURS) {
        const token = `--p-${key}`;
        expect(props.get(token)?.toUpperCase(), token).toBe(handoff.colour[name][key]?.value);
      }
      // Prettier spaces the arguments of rgba(); compare without the space after commas.
      const tight = (value: string | undefined) => value?.replace(/,\s+/g, ',');
      expect(tight(props.get('--p-shadow'))).toBe(tight(handoff.colour.shadow[name]));
      expect(tight(props.get('--p-scrim'))).toBe(tight(handoff.colour.scrim[name]));
    });
  }

  test('spacing, radii and the type scale', () => {
    const root = block(tokensCss, ROOT);
    for (const px of handoff.space_px) {
      expect(root.get(`--space-${px}`), `--space-${px}`).toBe(`${px}px`);
    }
    for (const [name, px] of Object.entries(handoff.radius_px)) {
      expect(root.get(`--radius-${name}`)).toBe(px === 0 ? '0' : `${px}px`);
    }
    for (const [role, { size, line }] of Object.entries(handoff.type.scale_px)) {
      expect(root.get(`--type-${role}-size`), role).toBe(`${size}px`);
      expect(root.get(`--type-${role}-line`), role).toBe(`${line}px`);
    }
  });

  test('motion tokens, with storyboard 2 replacing "select"', () => {
    const root = block(tokensCss, ROOT);
    for (const [name, { ms, easing }] of Object.entries(handoff.motion)) {
      if (name === 'select') {
        expect(root.has('--duration-select')).toBe(false);
        continue;
      }
      expect(root.get(`--duration-${name}`), name).toBe(`${ms}ms`);
      expect(resolve(root, `--easing-${name}`), name).toBe(easing);
    }
    expect(root.get('--duration-course-leg')).toBe('90ms');
    expect(root.get('--duration-course-cap')).toBe('500ms');
    expect(root.get('--duration-course-dim')).toBe('160ms');
  });

  test('off-scale component values are traced, not loose (CRITIQUE-1 finding 20)', () => {
    const root = block(tokensCss, ROOT);
    // The segment radius is the control radius less its border: concentric, so derived.
    expect(root.get('--radius-segment')).toBe(
      'calc(var(--radius-control) - var(--border-hairline))',
    );
    expect(handoff.space_px).not.toContain(6);
    expect(root.get('--control-gap')).toBe('6px');
  });

  test('mark patterns', () => {
    const root = block(tokensCss, ROOT);
    expect(root.get('--p-dash-conditional')).toBe(handoff.marks.conditional.dasharray);
    expect(root.get('--p-dash-heuristic')).toBe(handoff.marks.heuristic.dasharray);
    expect(root.get('--p-stroke-heuristic')).toBe(`${handoff.marks.heuristic.width_px}px`);
    expect(root.get('--p-stroke-mark')).toBe(`${handoff.marks.stroke_px}px`);
  });
});

describe('Night', () => {
  test('the data attribute and the system preference apply the same table', () => {
    expect([...block(tokensCss, NIGHT_MEDIA)]).toEqual([...block(tokensCss, NIGHT_ATTR)]);
  });

  test('Night overrides only primitives; semantic tokens are shared', () => {
    for (const key of block(tokensCss, NIGHT_ATTR).keys()) {
      expect(key.startsWith('--p-'), key).toBe(true);
    }
  });
});

const SURFACES = ['--surface', '--surface-raised', '--ring-1'];
const MARK_GROUNDS = [
  '--surface',
  '--surface-raised',
  '--ring-1',
  '--ring-2',
  '--ring-3',
  '--ring-4',
];
const TEXT = ['--text', '--text-secondary', '--text-body', '--pull-request'];
const MARKS = [
  '--mark',
  '--mark-dimmed',
  '--pull-request',
  '--focus',
  '--border-control',
  '--level-filled',
  '--basis-confirmed-stroke',
  '--basis-conditional-stroke',
  '--basis-heuristic-stroke',
  '--basis-not-analysed-stroke',
];

describe.each(['day', 'night'] as const)('WCAG AA in %s', (name) => {
  const props = theme(name);
  const ratio = (fg: string, bg: string) => contrast(resolve(props, fg), resolve(props, bg));

  test.each(TEXT.flatMap((fg) => SURFACES.map((bg) => [fg, bg] as const)))(
    'text %s on %s is at least 4.5:1',
    (fg, bg) => {
      expect(ratio(fg, bg)).toBeGreaterThanOrEqual(4.5);
    },
  );

  test('text on the changed-row wash is at least 4.5:1', () => {
    expect(ratio('--text', '--pull-request-wash')).toBeGreaterThanOrEqual(4.5);
    expect(ratio('--pull-request', '--pull-request-wash')).toBeGreaterThanOrEqual(4.5);
  });

  test.each(MARKS.flatMap((fg) => MARK_GROUNDS.map((bg) => [fg, bg] as const)))(
    'mark %s on %s is at least 3:1',
    (fg, bg) => {
      expect(ratio(fg, bg)).toBeGreaterThanOrEqual(3);
    },
  );
});

describe.each(['day', 'night'] as const)('state fills in %s (ADR-0042)', (name) => {
  const props = theme(name);
  const ratio = (fg: string, bg: string) => contrast(resolve(props, fg), resolve(props, bg));
  const FILLS = [
    '--control-hover-fill',
    '--control-press-fill',
    '--control-disabled-fill',
    '--row-hover-fill',
    '--row-press-fill',
    '--row-selected-fill',
    '--code-highlight-fill',
  ];

  test.each(FILLS)('%s is never a ring tint, so no state reads as a hop count', (fill) => {
    const rings = ['--ring-1', '--ring-2', '--ring-3', '--ring-4'].map((r) => resolve(props, r));
    expect(rings).not.toContain(resolve(props, fill));
  });

  test.each(FILLS.flatMap((bg) => TEXT.map((fg) => [fg, bg] as const)))(
    'text %s on %s is at least 4.5:1',
    (fg, bg) => {
      expect(ratio(fg, bg)).toBeGreaterThanOrEqual(4.5);
    },
  );

  test('hover still shows on a raised surface (popover, inspector)', () => {
    expect(ratio('--p-state-1', '--surface-raised')).toBeGreaterThanOrEqual(1.1);
  });

  test('the three steps darken (Day) or lighten (Night) away from the ground, in order', () => {
    const steps = ['--p-state-1', '--p-state-2', '--p-state-3'].map((s) => ratio(s, '--surface'));
    expect(steps[0]).toBeGreaterThan(1.05);
    expect(steps[1]).toBeGreaterThan(steps[0] ?? 0);
    expect(steps[2]).toBeGreaterThan(steps[1] ?? 0);
  });
});

describe('the basis grammar is pattern, not colour', () => {
  const root = block(tokensCss, ROOT);
  const BASES = ['confirmed', 'conditional', 'heuristic', 'not-analysed'];
  const signature = (b: string) =>
    ['dash', 'cap', 'width', 'fill'].map((part) => resolve(root, `--basis-${b}-${part}`)).join('|');

  test('each basis has its own dash, cap, width and fill', () => {
    expect(new Set(BASES.map(signature)).size).toBe(BASES.length);
  });

  test('the three line bases share one stroke colour and differ in dash pattern', () => {
    const lines = ['confirmed', 'conditional', 'heuristic'];
    expect(new Set(lines.map((b) => resolve(root, `--basis-${b}-dash`))).size).toBe(3);
    expect(new Set(lines.map((b) => root.get(`--basis-${b}-stroke`))).size).toBe(1);
  });

  test('not analysed is a hatch fill, never a dash', () => {
    expect(resolve(root, '--basis-not-analysed-dash')).toBe('none');
    expect(resolve(root, '--basis-not-analysed-fill')).toMatch(/^hatch /);
  });

  test('the underline hatch strip is drawn at 1.5 px, so it renders at 3:1 or more (C9.6b)', () => {
    // At the node's 0.75 px the 3 px strip measured 1.76:1 (Day) and 1.99:1 (Night) in Chrome.
    expect(resolve(root, '--strip-hatch-line')).toBe('1.5px');
  });

  test('the focus ring is solid ink, never dashed and never magenta', () => {
    expect(root.get('--focus-style')).toBe('solid');
    for (const name of ['day', 'night'] as const) {
      const props = theme(name);
      expect(resolve(props, '--focus')).toBe(resolve(props, '--p-ink'));
      expect(resolve(props, '--focus')).not.toBe(resolve(props, '--p-mag'));
    }
  });
});
