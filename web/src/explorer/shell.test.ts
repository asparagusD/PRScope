// The explorer's shell in jsdom (handoff E01, E07, E08): the title block, the panels at 1440
// and at 1024, test impact in three groups with designed empty lines, findings with their
// evidence and a jump, the strip, the Key as a popover and a page, and the theme switch.
import { readdirSync, readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { render, screen, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { tick } from 'svelte';
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import { layoutPlot } from '$web/plot/layout';
import { setMedia } from '../../tests/support/browser';
import { parseReport } from './data/read';
import type { Report } from './data/report.gen';
import { buildView } from './data/view';
import Explorer from './Explorer.svelte';
import FindingsPanel from './FindingsPanel.svelte';
import TestsPanel from './TestsPanel.svelte';
import { findingSentence, limitationLines } from './words';

const SAMPLES = resolve(dirname(fileURLToPath(import.meta.url)), '../../samples');
const read = (name: string): Report => {
  const result = parseReport(readFileSync(join(SAMPLES, name), 'utf8'));
  if (!result.ok) throw new Error(`${name}: ${result.problem.kind}`);
  return result.report;
};
const NAMES = readdirSync(SAMPLES)
  .filter((f) => f.endsWith('.json'))
  .sort();
const WIDE = '(min-width: 1440px)';

beforeAll(() => {
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(null);
});
afterEach(() => {
  setMedia(WIDE, false);
  history.replaceState(null, '', location.pathname);
  delete document.documentElement.dataset['theme'];
});

describe.each(NAMES)('test impact for %s', (name) => {
  const view = buildView(read(name));
  const { report } = view;

  it("draws E01's relation rows with their test-file counts, the untested modules and the means line", () => {
    const { container } = render(TestsPanel, { view });
    for (const relation of ['imports-changed', 'imports-affected', 'name-match']) {
      const row = container.querySelector(`[data-relation="${relation}"]`) as HTMLElement;
      const files = new Set(report.tests.filter((t) => t.relation === relation).map((t) => t.path));
      expect(row.querySelector('.n')?.textContent, relation).toBe(String(files.size));
    }
    expect(container.querySelectorAll('[data-relation="other"]')).toHaveLength(
      report.ambiguous_name_matches.length + report.conftest_scopes.length,
    );
    const untested = container.querySelector('.untested')?.textContent ?? '';
    const n = report.no_importing_test.length;
    if (n === 0)
      expect(untested.trim()).toBe(
        view.counts.changedPython > 0
          ? 'Every changed module has a test that imports it.'
          : 'No Python module changed.',
      );
    else {
      expect(untested).toContain(
        n === 1
          ? '1 changed module has no importing test:'
          : `${n} changed modules have no importing test:`,
      );
      expect(container.querySelectorAll('.untested .path-label')).toHaveLength(Math.min(n, 8));
      // Names are set apart by a comma and a space, so two never read as one path.
      expect(untested.split(', ').length).toBeGreaterThanOrEqual(Math.min(n, 8));
      if (n > 8) expect(untested).toContain(`and ${n - 8} more`);
    }
    expect(container.textContent).toContain('Related means connected by imports or naming.');
  });

  it('shows every finding in its words with its evidence, or the designed none line', () => {
    const { container } = render(FindingsPanel, { view, onselect: () => {} });
    const items = container.querySelectorAll('li.finding');
    expect(items).toHaveLength(Math.min(10, report.findings.length));
    report.findings.slice(0, 10).forEach((f, i) => {
      const item = items[i] as HTMLElement;
      expect(item.querySelector('.sentence')?.textContent).toBe(findingSentence(f));
      expect(item.querySelectorAll('dd')).toHaveLength(f.evidence.length);
    });
    if (report.findings.length === 0)
      expect(container.querySelector('.empty')?.textContent).toMatch(/^None\./);
  });
});

describe('the shell at 1440', () => {
  it('has the title block, findings, tests and limits on the left, score and inspector right', () => {
    setMedia(WIDE, true);
    const view = buildView(read('prscope-c8.json'));
    render(Explorer, { view, fragment: false });
    const r = view.report;
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(
      `Change ${r.pull_request.merge_base?.slice(0, 7)} … ${r.pull_request.head.slice(0, 7)}`,
    );
    expect(
      screen.getByText(`${r.stats.modules.toLocaleString('en-US')} modules`),
    ).toBeInTheDocument();
    const left = screen.getByRole('complementary', { name: 'Findings, tests and limits' });
    expect(within(left).getByRole('region', { name: 'Findings' })).toBeInTheDocument();
    expect(within(left).getByRole('region', { name: 'Related tests' })).toBeInTheDocument();
    const limits = within(left)
      .getAllByRole('listitem')
      .map((li) => li.textContent?.trim());
    for (const line of limitationLines(r)) expect(limits).toContain(line);
    const right = screen.getByRole('complementary', { name: 'Impact, findings and tests' });
    expect(
      within(right).getByRole('region', { name: 'Potential change impact' }),
    ).toBeInTheDocument();
    expect(within(right).getByRole('region', { name: 'Selected module' })).toBeInTheDocument();
  });

  it('jumps from a finding to its module and shows it in the inspector', async () => {
    setMedia(WIDE, true);
    const user = userEvent.setup();
    const view = buildView(read('deleted-module.json'));
    render(Explorer, { view, fragment: false });
    const finding = view.report.findings[0] as Report['findings'][number];
    const panel = screen.getByRole('region', { name: 'Findings' });
    await user.click(within(panel).getAllByRole('button', { name: /^Show/ })[0] as HTMLElement);
    expect(screen.getByRole('region', { name: 'Selected module' })).toHaveTextContent(
      finding.subject,
    );
  });
});

describe('the shell at 1024', () => {
  it('folds the chips into Filters and puts Impact, Findings and Tests in tabs', async () => {
    const user = userEvent.setup();
    const view = buildView(read('prscope-c8.json'));
    render(Explorer, { view, fragment: false });
    expect(screen.getByRole('button', { name: 'Filters' })).toBeInTheDocument();
    expect(screen.getByText('All 4 bases shown')).toBeInTheDocument();
    const tabs = screen.getByRole('tablist', { name: 'Side panels' });
    expect(
      within(tabs)
        .getAllByRole('tab')
        .map((t) => t.textContent?.trim()),
    ).toEqual([
      'Impact',
      `Findings ${view.report.findings.length}`,
      `Tests ${view.counts.relatedTests}`,
    ]);
    await user.click(screen.getByRole('button', { name: 'Read the findings' }));
    expect(within(tabs).getByRole('tab', { name: /^Findings/ })).toHaveAttribute(
      'aria-selected',
      'true',
    );
    expect(document.activeElement?.id).toBe('explorer-findings');
    expect(screen.getAllByRole('heading', { name: 'Limits of this analysis' })).toHaveLength(1);
  });

  it('draws no findings strip when there are none', () => {
    render(Explorer, { view: buildView(read('chain.json')), fragment: false });
    expect(screen.queryByRole('region', { name: 'Findings summary' })).toBeNull();
  });
});

describe('the Key', () => {
  it('goes back to the view it was opened from, the List included (G7 round 15)', async () => {
    history.replaceState(null, '', '#view=list&tab=transitive');
    render(Explorer, { view: buildView(read('prscope-c8.json')) });
    const trigger = screen.getByRole('button', { name: 'Key' });
    const surface = document.getElementById(trigger.getAttribute('popovertarget') ?? '');
    within(surface as HTMLElement)
      .getByRole('button', { name: 'Full key', hidden: true })
      .click();
    await tick();
    const page = screen.getByRole('article', { name: 'Key' });
    within(page).getByRole('button', { name: /Back/ }).click();
    await tick();
    expect(location.hash).toBe('#view=list&tab=transitive');
    expect(screen.getByRole('grid')).toBeInTheDocument();
    history.replaceState(null, '', location.pathname);
  });

  it('opens as a page from the popover, with the limits, and goes back', async () => {
    const user = userEvent.setup();
    const view = buildView(read('prscope-c8.json'));
    render(Explorer, { view });
    // jsdom does not open native popovers: check the wiring, then press the button inside.
    const trigger = screen.getByRole('button', { name: 'Key' });
    const surface = document.getElementById(trigger.getAttribute('popovertarget') ?? '');
    expect(surface).toHaveAttribute('popover', 'auto');
    const full = within(surface as HTMLElement).getByRole('button', {
      name: 'Full key',
      hidden: true,
    });
    expect(within(surface as HTMLElement).getByText('Confirmed import')).toBeInTheDocument();
    full.click();
    await tick();
    const page = screen.getByRole('article', { name: 'Key' });
    expect(within(page).getByText('Confirmed import')).toBeInTheDocument();
    expect(
      within(page).getByRole('heading', { name: 'Limits of this analysis' }),
    ).toBeInTheDocument();
    expect(location.hash).toBe('#view=key');
    await user.click(within(page).getByRole('button', { name: 'Back to the explorer' }));
    expect(screen.queryByRole('article', { name: 'Key' })).toBeNull();
    expect(location.hash).toBe('');
  });
});

describe('the theme', () => {
  it('switches Day and Night on the page only, with nothing stored', async () => {
    const user = userEvent.setup();
    render(Explorer, { view: buildView(read('chain.json')), fragment: false });
    await user.click(screen.getByRole('button', { name: 'Night' }));
    expect(document.documentElement.dataset['theme']).toBe('night');
    expect(localStorage.length + sessionStorage.length).toBe(0);
  });

  it('leaves the theme to the host page when embedded (handoff S03)', () => {
    render(Explorer, { view: buildView(read('chain.json')), fragment: false, themeToggle: false });
    expect(screen.queryByRole('group', { name: 'Theme' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Night' })).toBeNull();
  });
});

describe('content states in the shell (E09, E10a-c)', () => {
  const wide = () => setMedia(WIDE, true);

  it('no Python change: a designed message and the other files, never an empty sheet', () => {
    wide();
    render(Explorer, { view: buildView(read('no-python-change.json')), fragment: false });
    expect(screen.getByRole('heading', { name: 'No Python source changed' })).toBeInTheDocument();
    expect(screen.getByText('modified')).toBeInTheDocument();
    expect(document.querySelector('svg.plot, [role="group"][aria-label^="Plot"]')).toBeNull();
  });

  it('nothing affected and tests only: one note each, honest about what is not traced', () => {
    wide();
    const { unmount } = render(Explorer, {
      view: buildView(read('hostile-paths.json')),
      fragment: false,
    });
    expect(screen.getByRole('heading', { name: 'Nothing affected' })).toBeInTheDocument();
    unmount();
    render(Explorer, { view: buildView(read('prscope-tests-only.json')), fragment: false });
    expect(screen.getByRole('heading', { name: 'Only test files changed' })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Nothing affected' })).toBeNull();
  });

  it('an unparsed change: a warning banner that leads to the finding, and a hatched mark', async () => {
    wide();
    const user = userEvent.setup();
    const { container } = render(Explorer, {
      view: buildView(read('syntax-error-hub.json')),
      fragment: false,
    });
    expect(
      screen.getByText(/\(syntax-error\)\. Its 3 dependents are still found/),
    ).toBeInTheDocument();
    expect(container.querySelector('.node.changed.unparsed')).not.toBeNull();
    await user.click(screen.getByRole('button', { name: 'Show the finding' }));
    expect(document.activeElement?.id).toBe('explorer-findings');
  });

  it('a cut graph: a note above the page', () => {
    wide();
    render(Explorer, { view: buildView(read('large-synthetic-2600.json')), fragment: false });
    expect(
      screen.getByText(/import graph was cut at its size limit of 2,000 files/),
    ).toBeInTheDocument();
  });

  it('fifty findings: the first ten, then all on request', async () => {
    wide();
    const user = userEvent.setup();
    const { container } = render(Explorer, {
      view: buildView(read('fifty-findings.json')),
      fragment: false,
    });
    expect(container.querySelectorAll('li.finding')).toHaveLength(10);
    await user.click(screen.getByRole('button', { name: 'Show all 50 findings' }));
    expect(container.querySelectorAll('li.finding')).toHaveLength(50);
  });

  it('a plot in groups: the guide, and a sector opened from a group names its modules', async () => {
    wide();
    const user = userEvent.setup();
    const view = buildView(read('large-synthetic-2000.json'));
    const { container } = render(Explorer, { view, fragment: false });
    expect(screen.getByRole('heading', { name: 'How to read a large report' })).toBeInTheDocument();
    const group = container.querySelector<HTMLElement>('[data-stop="a:4:source:pkg7"]');
    group?.focus();
    await user.keyboard('{Enter}');
    const panel = screen.getByRole('region', { name: /^Sector pkg7/ });
    // E09: five modules (and the header row), then how many more the list holds.
    expect(within(panel).getAllByRole('row')).toHaveLength(6);
    await user.click(within(panel).getByRole('button', { name: 'and 15 more in the list' }));
    expect(screen.getByRole('searchbox', { name: 'Search paths' })).toHaveValue('pkg7/');
    expect(screen.getByRole('tab', { name: /^Transitive/ })).toHaveAttribute(
      'aria-selected',
      'true',
    );
  });
});

describe('the state pages (E10a, E10c)', () => {
  it('E10a: a caption line, the empty score scale under its note, and no hint about rings', () => {
    setMedia(WIDE, true);
    const { container } = render(Explorer, {
      view: buildView(read('no-python-change.json')),
      fragment: false,
    });
    expect(container.querySelector('.no-python')?.previousElementSibling?.textContent).toBe(
      '0 modules plotted · 1 other file changed',
    );
    expect(screen.getByText(/no impact was scored/)).toBeInTheDocument();
    expect(container.querySelector('.scale[role="img"]')).not.toBeNull();
    expect(screen.queryByText(/Select a ring number/)).toBeNull();
  });

  it('E10c: the parse-failure banner sits above the toolbar', () => {
    const { container } = render(Explorer, {
      view: buildView(read('syntax-error-hub.json')),
      fragment: false,
    });
    const banner = container.querySelector('.banner') as HTMLElement;
    const toolbar = container.querySelector('.toolbar') as HTMLElement;
    expect(banner.compareDocumentPosition(toolbar) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });
});

describe('widths and print (C10.7b)', () => {
  const NARROW = '(max-width: 1023px)';
  afterEach(() => setMedia(NARROW, false));

  it('at 1024 the inspector takes the side column in place of the tabs (E02 1024)', async () => {
    const user = userEvent.setup();
    const view = buildView(read('prscope-c8.json'));
    render(Explorer, { view, fragment: false });
    await user.click(screen.getByRole('button', { name: 'List' }));
    const row = within(screen.getByRole('grid')).getAllByRole('row')[1] as HTMLElement;
    await user.click(row);
    const side = screen.getByRole('complementary', { name: 'Impact, findings and tests' });
    const panel = within(side).getByRole('region', { name: 'Selected module' });
    expect(panel).toHaveTextContent((row.dataset['id'] ?? '').slice(2));
    expect(document.querySelector('dialog.drawer')).toBeNull();
    expect(within(side).queryByRole('tablist', { name: 'Side panels' })).toBeNull();
    expect(within(side).getByRole('heading', { name: 'Limits of this analysis' })).toBeTruthy();
    await user.click(within(panel).getByRole('button', { name: 'Clear the selection' }));
    expect(within(side).getByRole('tablist', { name: 'Side panels' })).toBeInTheDocument();
  });

  it('below 1024 the inspector is a drawer that opens with a selection and closes with it', async () => {
    setMedia(NARROW, true);
    const user = userEvent.setup();
    const view = buildView(read('prscope-c8.json'));
    render(Explorer, { view, fragment: false });
    expect(document.querySelector('dialog.drawer')).toBeNull();
    const row = within(screen.getByRole('grid')).getAllByRole('row')[1] as HTMLElement;
    await user.click(row);
    // A native modal dialog; jsdom has no showModal, so it is found among the hidden.
    const drawer = document.querySelector('dialog.drawer') as HTMLDialogElement;
    expect(drawer.getAttribute('aria-label')).toBe('Selected module');
    expect(drawer).toHaveTextContent((row.dataset['id'] ?? '').slice(2));
    within(drawer).getByRole('button', { name: 'Clear the selection', hidden: true }).click();
    await tick();
    expect(document.querySelector('dialog.drawer')).toBeNull();
  });

  it('at 1440 a selection puts the inspector above the score (E02)', async () => {
    setMedia(WIDE, true);
    const user = userEvent.setup();
    render(Explorer, { view: buildView(read('prscope-c8.json')), fragment: false });
    await user.click(screen.getByRole('button', { name: 'List' }));
    await user.click(within(screen.getByRole('grid')).getAllByRole('row')[1] as HTMLElement);
    const panel = screen.getByRole('region', { name: 'Selected module' });
    const score = screen.getByRole('heading', { name: 'Potential change impact' });
    expect(panel.compareDocumentPosition(score) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it('"Show in list" opens the table that holds the selected module, still selected (E02)', async () => {
    setMedia(WIDE, true);
    const user = userEvent.setup();
    const view = buildView(read('prscope-c8.json'));
    const { container } = render(Explorer, { view, fragment: false });
    const deep = view.report.affected.find((a) => a.hops > 1) ?? view.report.affected[0];
    const mark = container.querySelector<SVGGElement>(`svg.plot [data-path="${deep?.path}"]`);
    mark?.focus();
    await user.keyboard('{Enter}');
    await user.click(screen.getByRole('button', { name: 'Show in list' }));
    const tab = (deep?.hops ?? 1) > 1 ? /^Transitive/ : /^Direct/;
    expect(screen.getByRole('tab', { name: tab })).toHaveAttribute('aria-selected', 'true');
    const row = container.querySelector(`[data-id="m:${deep?.path}"]`);
    expect(row).toHaveAttribute('aria-selected', 'true');
  });

  it('below 1024 the list comes first and the plot below it, with no view switch', () => {
    setMedia(NARROW, true);
    const { container } = render(Explorer, {
      view: buildView(read('prscope-c8.json')),
      fragment: false,
    });
    expect(screen.queryByRole('group', { name: 'View' })).toBeNull();
    const main = container.querySelector('.main') as HTMLElement;
    const order = [...main.children].map((el) => el.className.split(' ')[0]);
    expect(order.indexOf('list')).toBeLessThan(order.indexOf('plot-section'));
    expect(within(main).getByRole('heading', { name: 'Plot' })).toBeInTheDocument();
    expect(within(main).getByRole('grid')).toBeInTheDocument();
  });

  it('below 1024 the side tabs offer Impact only when it holds something (CRITIQUE-2 #9)', () => {
    setMedia(NARROW, true);
    render(Explorer, { view: buildView(read('prscope-c8.json')), fragment: false });
    const tabs = within(screen.getByRole('tablist', { name: 'Side panels' }));
    expect(tabs.queryByRole('tab', { name: /^Impact/ })).toBeNull();
    expect(tabs.getByRole('tab', { name: /^Findings/ })).toHaveAttribute('aria-selected', 'true');
  });

  it('below 1024 a large report keeps the Impact tab for its guide', () => {
    setMedia(NARROW, true);
    render(Explorer, { view: buildView(read('large-synthetic-2000.json')), fragment: false });
    const tabs = within(screen.getByRole('tablist', { name: 'Side panels' }));
    expect(tabs.getByRole('tab', { name: /^Impact/ })).toHaveAttribute('aria-selected', 'true');
  });

  it('prints a one-page summary in the report words, with the limits', () => {
    const view = buildView(read('prscope-c8.json'));
    const { container } = render(Explorer, { view, fragment: false });
    const summary = container.querySelector('.print-summary') as HTMLElement;
    expect(summary.textContent).toContain('84 / 100');
    expect(summary.textContent).toContain('57 Python files changed · 24 direct dependents');
    expect(summary.textContent).toContain('It is not the chance that the change contains a defect');
    for (const line of limitationLines(view.report)) expect(summary.textContent).toContain(line);
  });
});

describe('opening a sector (E09)', () => {
  it('a group opens its sector wide, a module of it keeps it open, and Escape closes it', async () => {
    const { container } = render(Explorer, {
      view: buildView(read('large-synthetic-2000.json')),
      fragment: false,
    });
    const marks = () => container.querySelectorAll('[data-stop^="m:pkg7/"]').length;
    const groups = () => container.querySelectorAll('[data-stop$=":source:pkg7"]').length;
    const open = () => container.querySelector('.sector-label.open')?.textContent?.trim();
    expect(groups()).toBeGreaterThan(0);
    (container.querySelector('[data-stop="a:4:source:pkg7"]') as SVGGElement).dispatchEvent(
      new MouseEvent('click', { bubbles: true }),
    );
    await tick();
    expect(marks()).toBe(20);
    expect(groups()).toBe(0);
    expect(open()).toBe('pkg7 20 (open)');
    expect(screen.getByRole('heading', { name: /^Sector pkg7/ })).toBeInTheDocument();
    expect(container.textContent).toContain('sector pkg7 opened');
    (container.querySelector('[data-stop^="m:pkg7/"]') as SVGGElement).dispatchEvent(
      new MouseEvent('click', { bubbles: true }),
    );
    await tick();
    expect(marks()).toBe(20);
    expect(open()).toBe('pkg7 20 (open)');
    const plot = container.querySelector('[data-stop^="m:pkg7/"]') as SVGGElement;
    plot.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    await tick();
    expect(groups()).toBeGreaterThan(0);
    expect(open()).toBeUndefined();
  });
  const big = () =>
    render(Explorer, { view: buildView(read('large-synthetic-2000.json')), fragment: false });
  const stopOf = () => document.activeElement?.getAttribute('data-stop') ?? null;

  it('keeps keyboard focus in the plot when a sector opens and when it closes (G7 round 10)', async () => {
    const { container } = big();
    const group = container.querySelector('[data-stop="a:4:source:pkg7"]') as SVGGElement;
    group.focus();
    group.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
    await tick();
    await tick();
    // The group is gone: focus is on the first of its modules, now a mark.
    expect(stopOf()).toMatch(/^m:pkg7\//);
    const mark = document.activeElement as SVGGElement;
    expect(mark.getAttribute('data-ring')).toBe('4');
    mark.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
    await tick();
    mark.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    await tick();
    await tick();
    expect(stopOf()).toBe('a:4:source:pkg7');
  });

  it('"Close sector" hands focus back to the plot', async () => {
    const { container } = big();
    (container.querySelector('[data-stop="a:4:source:pkg7"]') as SVGGElement).dispatchEvent(
      new MouseEvent('click', { bubbles: true }),
    );
    await tick();
    const close = screen.getByRole('button', { name: 'Close sector' });
    close.focus();
    close.click();
    // The hand-back runs a task after the click, once the panel has gone.
    await vi.waitFor(() =>
      expect(container.querySelector('.plot')?.contains(document.activeElement)).toBe(true),
    );
  });

  it('an open sector names no module, keeps "1 changed" at the centre and a shorter caption', async () => {
    const { container } = big();
    const line = () => [...container.querySelectorAll('.caption .part')].map((p) => p.textContent);
    const rest = line();
    expect(rest).toContain('761 at 4 hops');
    (container.querySelector('[data-stop="a:4:source:pkg7"]') as SVGGElement).dispatchEvent(
      new MouseEvent('click', { bubbles: true }),
    );
    await tick();
    expect(container.querySelectorAll('.plot .mark-label')).toHaveLength(0);
    expect(container.querySelector('.plot text.caption')?.textContent?.replace(/\s+/g, ' ')).toBe(
      '1 changed',
    );
    // E09's line: the sector in place of the counts by hop, which the rings and the panel keep.
    expect(line()).toEqual([
      '2,000 modules plotted',
      '1 changed',
      'sector pkg7 opened',
      '100 not reached',
    ]);
    // The caption keeps two lines' height on a large report, so the plot does not move.
    expect(container.querySelector('.caption')?.classList.contains('held')).toBe(true);
  });

  it('a link to a module drawn only inside a group opens its sector', () => {
    const view = buildView(read('large-synthetic-2000.json'));
    const closed = layoutPlot(view, { size: 720 });
    const path = closed.aggregates.find((a) => a.sector === 'source:pkg7' && a.count > 1)
      ?.members[0] as string;
    history.replaceState(null, '', `#sel=${encodeURIComponent(`m:${path}`)}`);
    const { container } = render(Explorer, { view });
    expect(container.querySelector('.sector-label.open')?.textContent?.trim()).toBe(
      'pkg7 20 (open)',
    );
    expect(container.querySelector(`[data-path="${path}"]`)?.getAttribute('aria-pressed')).toBe(
      'true',
    );
    history.replaceState(null, '', location.pathname);
  });
});
