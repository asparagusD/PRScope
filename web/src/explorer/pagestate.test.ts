// The explorer page with what it may find in its report block (E10d, E10e): nothing, damaged
// data, a newer format, or a good report. Each problem is a designed message that says what
// to do; none draws anything from the report; a good report draws the explorer.
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { render, screen } from '@testing-library/svelte';
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import App from './App.svelte';
import { DATA_ID } from './data/read';

const SAMPLES = resolve(dirname(fileURLToPath(import.meta.url)), '../../samples');
const chain = readFileSync(join(SAMPLES, 'chain.json'), 'utf8');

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
  document.getElementById(DATA_ID)?.remove();
  history.replaceState(null, '', location.pathname);
});

function embed(text: string | null) {
  if (text === null) return;
  const block = document.createElement('script');
  block.type = 'application/json';
  block.id = DATA_ID;
  block.textContent = text;
  document.head.append(block);
}

describe('the explorer page', () => {
  it('with no report block: says there is no report and what to open', () => {
    render(App);
    expect(
      screen.getByRole('heading', { name: 'There is no report on this page' }),
    ).toBeInTheDocument();
    expect(screen.getByText(/Nothing below is from it\./)).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Potential change impact' })).toBeNull();
  });

  it('with damaged data: names where it broke, as text, and offers to copy it', () => {
    const broken = JSON.parse(chain) as { affected: { hops: unknown }[] };
    (broken.affected[0] as { hops: unknown }).hops = '<img src=x onerror=alert(1)>';
    embed(JSON.stringify(broken));
    const { container } = render(App);
    expect(screen.getByRole('heading', { name: 'The report data is damaged' })).toBeInTheDocument();
    expect(container.querySelector('code')?.textContent).toMatch(/^\/affected\/0\/hops: /);
    expect(container.querySelector('img')).toBeNull();
    expect(screen.getByRole('button', { name: 'Copy the error' })).toBeInTheDocument();
    expect(screen.queryByText(/src\//)).toBeNull();
  });

  it('with a newer format: reads nothing of it and says what to open instead', () => {
    const newer = JSON.parse(chain) as Record<string, unknown>;
    newer['schema_version'] = '2.0';
    embed(JSON.stringify(newer));
    render(App);
    expect(
      screen.getByRole('heading', { name: 'This report is newer than this page' }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/report format 2\.0\. This page reads format 1\.x/),
    ).toBeInTheDocument();
    expect(screen.queryByText(/src\//)).toBeNull();
  });

  it('with not even JSON: damaged, never a stack trace', () => {
    embed('{"schema_version": "1.1", ');
    render(App);
    expect(screen.getByText('the report is not valid JSON')).toBeInTheDocument();
  });

  it('with a good report: the explorer, in one main landmark', () => {
    embed(chain);
    render(App);
    expect(screen.getAllByRole('main')).toHaveLength(1);
    expect(screen.getByRole('heading', { name: /^Change / })).toBeInTheDocument();
  });
});
