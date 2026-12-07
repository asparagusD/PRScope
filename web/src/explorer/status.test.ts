// Status messages (WCAG 4.1.3): a search or a filter changes what is shown without moving focus,
// so one polite region says how many modules are shown. It stays silent on load, waits for
// typing to pause, and says nothing about selection or focus, which their own states announce.
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { render, screen } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import { setMedia } from '../../tests/support/browser';
import { BASES } from '$web/ui/marks/basis';
import { parseReport } from './data/read';
import { buildView } from './data/view';
import Explorer from './Explorer.svelte';
import { basisCounts, NO_FILTERS, type Filters } from './list';

/** The explorer opens with tests not shown. */
const START: Filters = { ...NO_FILTERS, tests: false };

const SAMPLES = resolve(dirname(fileURLToPath(import.meta.url)), '../../samples');
const result = parseReport(readFileSync(join(SAMPLES, 'prscope-c8.json'), 'utf8'));
if (!result.ok) throw new Error(result.problem.kind);
const view = buildView(result.report);

beforeAll(() => {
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

const status = () => screen.getByRole('status');
const shown = (filters: Filters) => {
  const counts = basisCounts(view, filters);
  return BASES.reduce((n, b) => n + (filters.hidden.has(b) ? 0 : counts[b]), 0);
};
const said = (n: number) => `${n} ${n === 1 ? 'module' : 'modules'} shown`;

describe('the status region', () => {
  it('is polite, silent on load, and counts what a filter leaves', async () => {
    const user = userEvent.setup();
    render(Explorer, { view, fragment: false });
    expect(status()).toHaveAttribute('role', 'status');
    expect(status()).toHaveTextContent('');
    await user.click(screen.getByRole('button', { name: /Confirmed/, pressed: true }));
    const hidden = new Set(['confirmed'] as const);
    await vi.waitFor(() => expect(status()).toHaveTextContent(said(shown({ ...START, hidden }))));
  });

  it('waits for typing to pause, then counts the matches once', async () => {
    const user = userEvent.setup();
    render(Explorer, { view, fragment: false });
    await user.click(screen.getByRole('searchbox', { name: 'Search paths' }));
    await user.keyboard('reporting');
    expect(status()).toHaveTextContent('');
    await vi.waitFor(() =>
      expect(status()).toHaveTextContent(said(shown({ ...START, query: 'reporting' }))),
    );
  });

  it('says nothing when a module is selected', async () => {
    const user = userEvent.setup();
    render(Explorer, { view, fragment: false });
    await user.click(screen.getByRole('button', { name: 'List' }));
    const row = document.querySelector('tbody tr') as HTMLElement;
    await user.click(row);
    await new Promise((done) => setTimeout(done, 800));
    expect(status()).toHaveTextContent('');
  });
});
