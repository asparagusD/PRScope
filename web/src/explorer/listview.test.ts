// The List view and the explorer around it, in jsdom, on real samples: sorting, filtering,
// the selection shared with the plot, the fragment, the keyboard and windowing.
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { render, screen, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import { setMedia } from '../../tests/support/browser';
import { parseReport } from './data/read';
import type { Report } from './data/report.gen';
import { buildView } from './data/view';
import Explorer from './Explorer.svelte';
import { COLUMNS, DEFAULT_SORT, NO_FILTERS, rowsFor, type ListRow } from './list';
import ListTable from './ListTable.svelte';

const SAMPLES = resolve(dirname(fileURLToPath(import.meta.url)), '../../samples');
const read = (name: string): Report => {
  const result = parseReport(readFileSync(join(SAMPLES, name), 'utf8'));
  if (!result.ok) throw new Error(`${name}: ${result.problem.kind}`);
  return result.report;
};
const c8 = buildView(read('prscope-c8.json'));

// jsdom has no layout, no ResizeObserver and no canvas; bind:clientWidth needs an observer to
// exist, and PathLabel measures nothing without a canvas context.
beforeAll(() => {
  // The 1440 layout: chips in the toolbar, findings and tests in the left column.
  setMedia('(min-width: 1440px)', true);
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(null);
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
});
afterEach(() => history.replaceState(null, '', location.pathname));

const grid = () => screen.getByRole('grid');
const bodyRows = () => within(grid()).getAllByRole('row').slice(1);

async function openList(user: ReturnType<typeof userEvent.setup>, tab: string) {
  await user.click(screen.getByRole('button', { name: 'List' }));
  await user.click(screen.getByRole('tab', { name: new RegExp(`^${tab}`) }));
}

describe('the List view', () => {
  it('keeps the selection when switching between Plot and List', async () => {
    const user = userEvent.setup();
    render(Explorer, { view: c8, fragment: false });
    await openList(user, 'Direct');
    const row = bodyRows()[0] as HTMLElement;
    const id = row.dataset.id as string;
    await user.click(row);
    expect(row).toHaveAttribute('aria-selected', 'true');

    await user.click(screen.getByRole('button', { name: 'Plot' }));
    const mark = document.querySelector(`[data-stop="${CSS.escape(id)}"]`);
    expect(mark).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('region', { name: 'Selected module' })).toHaveTextContent(id.slice(2));

    await user.click(screen.getByRole('button', { name: 'List' }));
    const again = grid().querySelector(`tr[data-id="${CSS.escape(id)}"]`);
    expect(again).toHaveAttribute('aria-selected', 'true');
  });

  it('sorts by a column header, both ways, and says so', async () => {
    const user = userEvent.setup();
    render(Explorer, { view: c8, fragment: false });
    await openList(user, 'Direct');
    const header = screen.getByRole('columnheader', { name: /Module/ });
    expect(header).toHaveAttribute('aria-sort', 'ascending');
    await user.click(within(header).getByRole('button'));
    expect(header).toHaveAttribute('aria-sort', 'descending');
    const shown = bodyRows().map((r) => r.dataset.id);
    const expected = rowsFor(c8, 'direct', NO_FILTERS, { key: 'path', dir: 'desc' })
      .slice(0, shown.length)
      .map((r) => r.id);
    expect(shown).toEqual(expected);
    expect(screen.getByText(/sorted by module, Z to A/)).toBeInTheDocument();
  });

  it('turns a basis off: its rows go, and tabs read "shown of total"', async () => {
    const user = userEvent.setup();
    render(Explorer, { view: c8, fragment: false });
    await openList(user, 'Direct');
    const total = c8.counts.direct;
    await user.click(screen.getByRole('button', { name: /Confirmed/, pressed: true }));
    expect(screen.getByRole('tab', { name: /Direct/ })).toHaveTextContent(`0 of ${total}`);
    expect(screen.queryByRole('grid')).toBeNull();
    expect(screen.getByRole('heading', { name: 'No rows match' })).toBeInTheDocument();
    expect(screen.getByText(`The filters hide all ${total} rows of this table.`)).toBeVisible();
    await user.click(screen.getByRole('button', { name: 'Clear search and filters' }));
    expect(bodyRows()).toHaveLength(Math.min(total, 40));
  });

  it('searches paths case-insensitively, "/" focuses the field and Escape clears it', async () => {
    const user = userEvent.setup();
    render(Explorer, { view: c8, fragment: false });
    await openList(user, 'Changed');
    await user.keyboard('/');
    const field = screen.getByRole('searchbox', { name: 'Search paths' });
    expect(field).toHaveFocus();
    await user.keyboard('README');
    const matching = c8.report.changed.filter((c) =>
      c.path.toLowerCase().includes('readme'),
    ).length;
    expect(screen.getByRole('tab', { name: /Changed/ })).toHaveTextContent(
      `${matching} of ${c8.report.changed.length}`,
    );
    await user.keyboard('{Escape}');
    expect(field).toHaveValue('');
    await user.keyboard('zz-no-such-path');
    expect(screen.getByText(/No path in this table contains/)).toBeInTheDocument();
  });

  it('moves a roving focus with the arrows and selects with Enter, clears with Escape', async () => {
    const user = userEvent.setup();
    render(Explorer, { view: c8, fragment: false });
    await openList(user, 'Direct');
    const [first, second] = bodyRows() as [HTMLElement, HTMLElement];
    expect(first).toHaveAttribute('tabindex', '0');
    first.focus();
    await user.keyboard('{ArrowDown}');
    expect(second).toHaveFocus();
    await user.keyboard('{Enter}');
    expect(second).toHaveAttribute('aria-selected', 'true');
    await user.keyboard('{Escape}');
    expect(second).toHaveAttribute('aria-selected', 'false');
  });
});

describe('the fragment', () => {
  it('reflects the view, filters and selection, and a link restores them', async () => {
    const user = userEvent.setup();
    const { unmount } = render(Explorer, { view: c8 });
    await openList(user, 'Tests');
    await user.click(screen.getByRole('button', { name: /Heuristic/ }));
    const row = bodyRows()[0] as HTMLElement;
    await user.click(row);
    const hash = location.hash;
    expect(hash).toContain('view=list');
    expect(hash).toContain('tab=tests');
    expect(hash).toContain('hide=heuristic');
    expect(hash).toContain('sel=');
    unmount();

    history.replaceState(null, '', `${location.pathname}${hash}`);
    render(Explorer, { view: c8 });
    expect(screen.getByRole('tab', { name: /Tests/ })).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByRole('button', { name: /Heuristic/ })).toHaveAttribute(
      'aria-pressed',
      'false',
    );
    expect(
      grid().querySelector(`tr[data-id="${CSS.escape(row.dataset.id ?? '')}"]`),
    ).toHaveAttribute('aria-selected', 'true');
    expect(localStorage.length + sessionStorage.length).toBe(0);
  });
});

describe('long tables', () => {
  it('draw a window of rows and tell assistive technology the true size', async () => {
    const user = userEvent.setup();
    const big = buildView(read('large-synthetic-2000.json'));
    render(Explorer, { view: big, fragment: false });
    await openList(user, 'Transitive');
    const total = big.counts.transitive;
    expect(grid()).toHaveAttribute('aria-rowcount', String(total + 1));
    expect(bodyRows().length).toBeLessThanOrEqual(40);
    const last = bodyRows().at(-1) as HTMLElement;
    expect(Number(last.getAttribute('aria-rowindex'))).toBe(bodyRows().length + 1);
    bodyRows()[0]?.focus();
    await user.keyboard('{End}');
    const end = document.activeElement as HTMLElement;
    expect(end.getAttribute('aria-rowindex')).toBe(String(total + 1));
  });
});

describe('a hostile path', () => {
  it('is text, whole in its title, and never markup', () => {
    const head = `src/${'<img src=x onerror=alert(1)>'.repeat(10)}/${String.fromCodePoint(0x202e)}`;
    const path = `${head}${'a'.repeat(400 - head.length - 3)}.py`;
    expect(path).toHaveLength(400);
    const row: ListRow = {
      id: `m:${path}`,
      target: `m:${path}`,
      path,
      test: false,
      changed: false,
      hops: 2,
      basis: 'conditional',
      via: `line 3 → ${path}:9`,
      origin: path,
      change: '',
      severity: null,
    };
    const { container } = render(ListTable, {
      label: 'Hostile',
      columns: COLUMNS.transitive,
      rows: [row],
      sort: { key: 'path', dir: 'asc' },
      onsort: () => {},
      selected: null,
      onselect: () => {},
    });
    expect(container.querySelector('img')).toBeNull();
    expect(container.querySelectorAll('tbody tr.row')).toHaveLength(1);
    const label = container.querySelector('.cell.path .path-label');
    expect(label?.getAttribute('title')).toContain('<img src=x onerror=alert(1)>');
    expect(label?.getAttribute('title')).not.toContain(String.fromCodePoint(0x202e));
    expect(container.querySelector('table')?.getAttribute('aria-label')).toBe('Hostile');
  });
});

describe('rows that wrap and the window (E05, G7)', () => {
  const table = (name: string) => {
    const view = buildView(read(name));
    const rows = rowsFor(view, 'transitive', NO_FILTERS, { key: 'hops', dir: 'desc' });
    const { container } = render(ListTable, {
      label: 'Transitive',
      columns: COLUMNS.transitive,
      rows,
      sort: { key: 'hops', dir: 'desc' },
      onsort: () => {},
      selected: null,
      onselect: () => {},
    });
    return { rows, container };
  };

  it('draws every row of a table up to 200 rows, so a wrapped chain never upsets the window', () => {
    const { rows, container } = table('large-synthetic-150.json');
    expect(rows.length).toBeGreaterThan(40);
    expect(rows.length).toBeLessThanOrEqual(200);
    expect(container.querySelectorAll('tbody tr.row')).toHaveLength(rows.length);
    expect(container.querySelector('tr.spacer')).toBeNull();
    expect(container.querySelector('table.windowed')).toBeNull();
  });

  it('windows a longer table with one-line rows, the chain whole in its title', () => {
    const { rows, container } = table('large-synthetic-2000.json');
    expect(container.querySelector('table.windowed')).not.toBeNull();
    expect(container.querySelectorAll('tbody tr.row').length).toBeLessThan(rows.length);
    const via = container.querySelector('.cell.via .text');
    expect(via?.getAttribute('title')).toBe(rows[0]?.via);
  });
});

describe('the phone list (E10f)', () => {
  const NARROW = '(max-width: 1023px)';
  afterEach(() => setMedia(NARROW, false));
  const self = buildView(read('prscope-3541022.json'));

  it('shows nine rows and "Show all 29 direct dependents", then every row', async () => {
    setMedia(NARROW, true);
    const user = userEvent.setup();
    render(Explorer, { view: self, fragment: false });
    expect(bodyRows()).toHaveLength(9);
    await user.click(screen.getByRole('button', { name: 'Show all 29 direct dependents' }));
    expect(bodyRows()).toHaveLength(29);
    expect(screen.queryByRole('button', { name: /^Show all \d+ direct/ })).toBeNull();
  });

  it('shows every row when the selected one is past the ninth', () => {
    setMedia(NARROW, true);
    const rows = rowsFor(self, 'direct', NO_FILTERS, DEFAULT_SORT.direct);
    history.replaceState(null, '', `#sel=${encodeURIComponent(rows[20]?.id ?? '')}`);
    render(Explorer, { view: self });
    expect(bodyRows()).toHaveLength(29);
  });

  it('keeps the whole table at 1024 and wider', () => {
    render(Explorer, { view: self, fragment: false });
    expect(screen.queryByRole('button', { name: /^Show all \d+ direct/ })).toBeNull();
  });
});
