import { render, screen } from '@testing-library/svelte';
import { describe, expect, test } from 'vitest';
import { BASES, BASIS_WORD, type Basis, type NodeKind } from './basis';
import BasisChip from './BasisChip.svelte';
import { outlineStroke } from './geometry';
import Hatch from './Hatch.svelte';
import HopNumeral from './HopNumeral.svelte';
import Key from './Key.svelte';
import LevelMark from './LevelMark.svelte';
import LineStyle from './LineStyle.svelte';
import NodeMark from './NodeMark.svelte';
import PathLabel from './PathLabel.svelte';

const cp = (n: number) => String.fromCodePoint(n);

describe('LineStyle and Hatch', () => {
  test.each(BASES)('%s draws its own pattern and nothing else', (basis) => {
    const { container } = render(LineStyle, { basis });
    const svg = container.querySelector('svg');
    expect(svg).toHaveAttribute('data-basis', basis);
    expect(svg).toHaveAttribute('aria-hidden', 'true');
    const line = svg?.querySelector('line:not(pattern line)');
    if (basis === 'not-analysed') {
      expect(line).toBeNull();
      expect(svg?.querySelector('pattern')).toHaveAttribute('patternTransform', 'rotate(45)');
    } else {
      expect(line?.getAttribute('stroke-dasharray') ?? 'none').toBe(
        { confirmed: 'none', conditional: '6 3', heuristic: '0 3.5' }[basis],
      );
    }
  });

  test('chip borders and underlines are SVG strokes', () => {
    const chip = render(LineStyle, { basis: 'conditional', role: 'chip', width: 98, height: 24 });
    expect(chip.container.querySelector('rect')).toHaveAttribute('stroke-dasharray', '4 2');
    const under = render(LineStyle, { basis: 'not-analysed', role: 'underline', width: 96 });
    expect(under.container.querySelector('rect.strip')).toHaveAttribute('height', '3');
  });

  test('every hatch has its own pattern id', () => {
    const a = render(Hatch, { width: 22, height: 10 });
    const b = render(Hatch, { width: 22, height: 10, kind: 'node' });
    const ids = [a, b].map((r) => r.container.querySelector('pattern')?.id);
    expect(new Set(ids).size).toBe(2);
    expect(b.container.querySelector('pattern')).toHaveAttribute('width', '2.5');
  });

  test('a missing basis fails loudly', () => {
    expect(() => render(LineStyle, { basis: undefined as unknown as Basis })).toThrow(/basis/);
    expect(() => render(BasisChip, { basis: 'probable' as Basis })).toThrow(/basis/);
    // Only a changed node may go without a basis (it is the origin of the change).
    expect(() => render(NodeMark, { kind: 'source', basis: null })).toThrow(/basis/);
  });
});

describe('NodeMark renders every state', () => {
  const kinds: NodeKind[] = ['source', 'test'];
  const cases = kinds.flatMap((kind) => BASES.map((basis) => [kind, basis] as const));

  test.each(cases)('%s / %s', (kind, basis) => {
    const { container } = render(NodeMark, { kind, basis });
    const g = container.querySelector('g.node');
    expect(g).toHaveAttribute('data-kind', kind);
    expect(g).toHaveAttribute('data-basis', basis);
    const core = container.querySelector('.core');
    expect(core?.tagName).toBe(kind === 'source' ? 'circle' : 'rect');
    expect(core?.getAttribute('stroke-dasharray') ?? 'none').toBe(
      outlineStroke(kind, basis).dasharray ?? 'none',
    );
    expect(container.querySelector('pattern') !== null).toBe(basis === 'not-analysed');
  });

  test('changed, selected, focused and dimmed', () => {
    const changed = render(NodeMark, { kind: 'source', basis: 'heuristic', changed: true });
    expect(changed.container.querySelector('g')).toHaveClass('changed');
    expect(changed.container.querySelector('.core')).toHaveAttribute('r', '4.5');
    expect(changed.container.querySelector('.core')).not.toHaveAttribute('stroke-dasharray');

    const selected = render(NodeMark, { kind: 'test', basis: 'confirmed', selected: true });
    expect(selected.container.querySelector('.select-ring')).toHaveAttribute('r', '8.5');

    const focused = render(NodeMark, { kind: 'source', basis: 'confirmed', focused: true });
    expect(focused.container.querySelector('.focus-ring')).toHaveAttribute('r', '11');

    const dimmed = render(NodeMark, { kind: 'source', basis: 'conditional', dimmed: true });
    expect(dimmed.container.querySelector('g')).toHaveClass('dimmed');
    expect(dimmed.container.querySelector('.select-ring, .focus-ring')).toBeNull();
  });

  test('a labelled mark is an image; an unlabelled one is hidden', () => {
    render(NodeMark, { kind: 'source', basis: 'confirmed', label: 'graph.py, confirmed' });
    expect(screen.getByRole('img', { name: 'graph.py, confirmed' })).toBeInTheDocument();
    const { container } = render(NodeMark, { kind: 'source', basis: 'confirmed' });
    expect(container.querySelector('svg')).toHaveAttribute('aria-hidden', 'true');
  });
});

describe('BasisChip, HopNumeral and LevelMark', () => {
  test.each(BASES)('the %s chip carries its word', (basis) => {
    const { container } = render(BasisChip, { basis, compact: basis === 'heuristic' });
    const chip = container.querySelector('.basis-chip');
    expect(chip).toHaveTextContent(BASIS_WORD[basis]);
    expect(chip).toHaveAttribute('data-basis', basis);
    expect(chip?.classList.contains('compact')).toBe(basis === 'heuristic');
  });

  test('hop numerals keep zero and name their unit', () => {
    expect(render(HopNumeral, { hops: 0 }).container).toHaveTextContent('0');
    expect(render(HopNumeral, { hops: 3, variant: 'badge' }).container).toHaveTextContent('3 hops');
    expect(render(HopNumeral, { hops: 1, variant: 'badge' }).container).toHaveTextContent('1 hop');
    expect(() => render(HopNumeral, { hops: -1 })).toThrow(/whole number/);
    expect(() => render(HopNumeral, { hops: 1.5 })).toThrow(/whole number/);
  });

  test.each([
    ['low', 1],
    ['medium', 2],
    ['high', 3],
  ] as const)('level %s fills %i of 3 cells, with its word', (level, n) => {
    const { container } = render(LevelMark, { level });
    const word = level[0]?.toUpperCase() + level.slice(1);
    expect(screen.getByRole('img', { name: `Level ${word}, ${n} of 3` })).toBeInTheDocument();
    expect(container.querySelectorAll('.cell.on')).toHaveLength(n);
  });
});

describe('PathLabel', () => {
  test('never produces markup from its input', () => {
    const path = '<img src=x onerror="alert(1)">/<script>alert(2)</script>/&amp;<b>x</b>.py';
    const { container } = render(PathLabel, { path });
    expect(container.querySelector('img, script, b')).toBeNull();
    expect(container.querySelector('.path-label')).toHaveTextContent(path);
    expect(container.querySelector('.path-label')).toHaveAttribute('title', path);
  });

  test('control and bidirectional characters are shown as escapes', () => {
    const { container } = render(PathLabel, { path: `src/a${cp(0x202e)}b/c\nd.py` });
    expect(container.querySelector('.path-label')).toHaveTextContent('src/a\\u{202E}b/c\\nd.py');
  });

  test('upright for source, slanted for tests', () => {
    const src = render(PathLabel, { path: 'src/prscope/reporting/graph.py' });
    expect(src.container.querySelector('.path-label')).not.toHaveClass('test');
    const dirs = [...src.container.querySelectorAll('.dir')].map((d) => d.textContent).join('');
    expect(dirs).toBe('src/prscope/reporting/');
    expect(src.container.querySelector('.base')).toHaveTextContent('graph.py');
    const t = render(PathLabel, { path: 'tests/unit/test_context.py', test: true });
    expect(t.container.querySelector('.path-label')).toHaveClass('test');
  });

  test('middle truncation keeps the full path for assistive technology and the title', () => {
    const path = 'src/prscope/analysis/very_long_package_name/report_schema.py';
    const { container } = render(PathLabel, { path, max: 36 });
    const shown = container.querySelector('.shown');
    expect(shown).toHaveAttribute('aria-hidden', 'true');
    expect(shown?.textContent).toContain('…');
    expect(shown?.textContent?.endsWith('report_schema.py')).toBe(true);
    expect(container.querySelector('.visually-hidden')).toHaveTextContent(path);
  });

  test('each directory name is isolated so right-to-left names keep their place', () => {
    const hebrew = [0x05e9, 0x05dc, 0x05d5, 0x05dd].map(cp).join('');
    const arabic = [0x0645, 0x0631, 0x062d, 0x0628, 0x0627].map(cp).join('');
    const { container } = render(PathLabel, { path: `src/${hebrew}/${arabic}/x.py` });
    expect(container.querySelector('.path-label')).toHaveAttribute('dir', 'ltr');
    expect([...container.querySelectorAll('bdi')].map((b) => b.textContent)).toEqual([
      'src',
      hebrew,
      arabic,
      'x.py',
    ]);
  });
});

describe('the Key', () => {
  test('lists exactly the four bases and magenta, in grammar order', () => {
    const { container } = render(Key);
    const bases = [...container.querySelectorAll('li[data-basis]')].map((li) =>
      li.getAttribute('data-basis'),
    );
    expect(bases).toEqual([...BASES]);
    const magenta = container.querySelectorAll('li[data-pull-request]');
    expect(magenta).toHaveLength(1);
    // Magenta appears only in that entry, and only as a changed mark.
    expect(container.querySelectorAll('g.changed')).toHaveLength(1);
    expect(magenta[0]?.querySelector('g.changed')).not.toBeNull();
    expect(screen.getByRole('region', { name: 'Key' })).toBeInTheDocument();
  });

  test('each basis entry is drawn by LineStyle, the same mark the views use', () => {
    const { container } = render(Key);
    for (const basis of BASES) {
      const li = container.querySelector(`li[data-basis="${basis}"]`);
      expect(li?.querySelector('svg.line-style')).toHaveAttribute('data-basis', basis);
    }
  });
});
