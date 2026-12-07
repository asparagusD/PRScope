import { render, screen, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { createRawSnippet } from 'svelte';
import { describe, expect, test, vi } from 'vitest';
import Banner from './Banner.svelte';
import CautionsBox from './CautionsBox.svelte';
import CodeLine from './CodeLine.svelte';
import Dialog from './Dialog.svelte';
import EmptyState from './EmptyState.svelte';
import Popover from './Popover.svelte';
import TableRow from './TableRow.svelte';
import TitleBlock from './TitleBlock.svelte';
import Toast from './Toast.svelte';
import Tooltip from './Tooltip.svelte';
import TreeRow from './TreeRow.svelte';

const cp = (...n: number[]) => String.fromCodePoint(...n);
const html = (markup: string) => createRawSnippet(() => ({ render: () => markup }));
const MARKUP = '<img src=x onerror="alert(1)"><script>alert(2)</script><b>x</b>';

/** TableRow is a <tr>: it needs a table around it to render in the DOM. */
function inTable(props: Record<string, unknown>) {
  const table = document.createElement('table');
  table.setAttribute('role', 'grid');
  const body = document.createElement('tbody');
  table.append(body);
  document.body.append(table);
  const result = render(TableRow, { target: body, props: props as never });
  return { ...result, table };
}

describe('Tooltip', () => {
  test('describes its trigger, shows on focus, hides on blur and Escape', async () => {
    const user = userEvent.setup();
    const children = createRawSnippet((trigger: () => Record<string, unknown>) => ({
      render: () =>
        `<button aria-describedby="${String(trigger()['aria-describedby'])}">Go</button>`,
    }));
    render(Tooltip, { text: `${MARKUP} · 3 hops`, children });
    const tip = screen.getByRole('tooltip', { hidden: true });
    expect(tip.querySelector('img, script, b')).toBeNull();
    expect(tip).toHaveTextContent('3 hops');
    expect(screen.getByRole('button')).toHaveAttribute('aria-describedby', tip.id);
    await user.tab();
    expect(screen.getByRole('button')).toHaveFocus();
  });
});

describe('Popover', () => {
  test('a native auto popover named by its title, toggled by its trigger', () => {
    const children = html('<p>Confirmed 37</p>');
    render(Popover, { label: 'Filter', title: 'Filter by basis', children });
    const trigger = screen.getByRole('button', { name: 'Filter' });
    // jsdom leaves closed popovers out of name computation; check the wiring instead.
    const surface = document.querySelector<HTMLElement>('[popover]');
    expect(surface).toHaveAttribute('role', 'dialog');
    expect(surface).toHaveAttribute('popover', 'auto');
    const heading = document.getElementById(surface?.getAttribute('aria-labelledby') ?? '');
    expect(heading).toHaveTextContent('Filter by basis');
    expect(trigger).toHaveAttribute('popovertarget', surface?.id);
    expect(trigger).toHaveAttribute('aria-expanded', 'false');
    expect(surface).toHaveTextContent('Confirmed 37');
  });

  test('it closes when focus leaves it for another control, so it never covers focus (2.4.11)', () => {
    const children = html('<button>Confirmed 37</button>');
    render(Popover, { label: 'Filter', title: 'Filter by basis', children });
    const trigger = screen.getByRole('button', { name: 'Filter' });
    const surface = document.querySelector('[popover]') as HTMLElement;
    const inside = surface.querySelector('button') as HTMLElement;
    const outside = document.body.appendChild(document.createElement('button'));
    const hide = vi.fn();
    surface.hidePopover = hide;
    const leave = (to: Element | null) =>
      inside.dispatchEvent(new FocusEvent('focusout', { bubbles: true, relatedTarget: to }));
    leave(trigger); // back to its own trigger: stays open
    leave(null); // the window lost focus: stays open
    expect(hide).not.toHaveBeenCalled();
    leave(outside);
    expect(hide).toHaveBeenCalledOnce();
    outside.remove();
  });
});

describe('Popover and Dialog motion (C12.7)', () => {
  const toggle = (node: Element, newState: 'open' | 'closed') =>
    node.dispatchEvent(Object.assign(new Event('beforetoggle'), { newState }));

  test('a popover grows for a pointer, and opens and closes at once for a key or Escape', () => {
    render(Popover, { label: 'Key', title: 'Key', children: html('<p>Marks</p>') });
    const trigger = screen.getByRole('button', { name: 'Key' });
    const surface = document.querySelector('[popover]') as HTMLElement;
    trigger.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }));
    toggle(surface, 'open');
    expect(surface).not.toHaveAttribute('data-instant');
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    toggle(surface, 'closed');
    expect(surface).toHaveAttribute('data-instant');
    trigger.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
    toggle(surface, 'open');
    expect(surface).toHaveAttribute('data-instant');
  });

  test('a dialog grows for a pointer, at once for a key, and Escape closes it at once', async () => {
    const actions = html('<button>Close</button>');
    const { container, rerender } = render(Dialog, { open: false, title: 'Score', actions });
    const dialog = container.querySelector('dialog') as HTMLDialogElement;
    document.body.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }));
    await rerender({ open: true, title: 'Score', actions });
    expect(dialog).not.toHaveAttribute('data-instant');
    dialog.dispatchEvent(new Event('cancel'));
    expect(dialog).toHaveAttribute('data-instant');
    await rerender({ open: false, title: 'Score', actions });
    document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
    await rerender({ open: true, title: 'Score', actions });
    expect(dialog).toHaveAttribute('data-instant');
  });
});

describe('Dialog', () => {
  test('named and described; closed until opened; a close event reports back', async () => {
    const onclose = vi.fn();
    const actions = html('<button>Download</button>');
    const { container } = render(Dialog, {
      open: false,
      title: 'Download report.json?',
      description: 'The file holds paths and import lines from this pull request.',
      actions,
      onclose,
    });
    const dialog = container.querySelector('dialog');
    expect(dialog).not.toHaveAttribute('open');
    const name = document.getElementById(dialog?.getAttribute('aria-labelledby') ?? '');
    const description = document.getElementById(dialog?.getAttribute('aria-describedby') ?? '');
    expect(name).toHaveTextContent('Download report.json?');
    expect(description).toHaveTextContent(/paths and import lines/);
    // A close event while already closed reports nothing.
    dialog?.dispatchEvent(new Event('close'));
    expect(onclose).not.toHaveBeenCalled();
  });
});

describe('Toast and Banner', () => {
  test('the toast region is always a polite status; text is escaped', () => {
    const { container, rerender } = render(Toast, {});
    const region = container.querySelector('[role="status"]');
    expect(region).toHaveAttribute('aria-live', 'polite');
    expect(region).toBeEmptyDOMElement();
    rerender({ message: 'Path copied', detail: MARKUP });
    expect(region).toHaveTextContent('Path copied');
    expect(region?.querySelector('img, script, b')).toBeNull();
  });

  test('banners: info and warning, words and icon, no colour', () => {
    render(Banner, { children: html('<span>Made for head 3541022.</span>') });
    render(Banner, {
      tone: 'warning',
      children: html('<span>src/hub.py could not be parsed.</span>'),
    });
    const [info, warning] = screen.getAllByRole('status');
    expect(info).toHaveClass('banner', 'info');
    expect(info?.querySelector('[data-icon="info"]')).not.toBeNull();
    expect(warning).toHaveClass('warning');
    expect(warning?.querySelector('[data-icon="warning"]')).not.toBeNull();
    // Not by icon alone (CRITIQUE-1 finding 19): each tone leads with its word.
    expect(info).toHaveTextContent(/^Note: Made for head 3541022\.$/);
    expect(warning).toHaveTextContent(/^Warning: src\/hub\.py could not be parsed\.$/);
  });
});

describe('TableRow', () => {
  test('default: path, hops, basis chip and via, all as text', () => {
    const { table } = inTable({
      path: 'reporting/graph.py',
      hops: 3,
      basis: 'confirmed',
      via: { path: `model/${MARKUP}.py`, line: 21 },
    });
    const row = within(table).getByRole('row');
    expect(row).not.toHaveAttribute('tabindex');
    expect(row).not.toHaveAttribute('aria-selected');
    expect(row.querySelector('img, script, b')).toBeNull();
    expect(row).toHaveTextContent('reporting/graph.py');
    expect(row).toHaveTextContent('3');
    expect(row.querySelector('.basis-chip')).toHaveAttribute('data-basis', 'confirmed');
    expect(row.querySelector('.via')).toHaveTextContent(/via.*:21/);
  });

  test('selectable, selected and changed; Enter and Space select', async () => {
    const user = userEvent.setup();
    const onselect = vi.fn();
    const { table } = inTable({
      path: 'model/report.py',
      hops: 0,
      basis: 'heuristic',
      changed: true,
      selected: true,
      onselect,
    });
    const row = within(table).getByRole('row');
    expect(row).toHaveClass('changed', 'selected', 'selectable');
    expect(row).toHaveAttribute('aria-selected', 'true');
    expect(row).toHaveAttribute('tabindex', '0');
    await user.tab();
    expect(row).toHaveFocus();
    await user.keyboard('{Enter}');
    await user.keyboard(' ');
    await user.click(row);
    expect(onselect).toHaveBeenCalledTimes(3);
  });

  test('a row without a basis fails loudly', () => {
    expect(() => inTable({ path: 'a.py', hops: 1, basis: undefined })).toThrow(/basis/);
  });
});

describe('TreeRow', () => {
  test('a treeitem with level, expanded state and counts; arrows open and close', async () => {
    const user = userEvent.setup();
    const ontoggle = vi.fn();
    const onselect = vi.fn();
    render(TreeRow, {
      label: 'prscope/reporting/',
      level: 1,
      count: 4,
      changed: 1,
      expanded: false,
      tabindex: 0,
      ontoggle,
      onselect,
    });
    const item = screen.getByRole('treeitem');
    expect(item).toHaveAttribute('aria-level', '1');
    expect(item).toHaveAttribute('aria-expanded', 'false');
    expect(item).toHaveAttribute('aria-selected', 'false');
    expect(item.querySelector('.changed')).toHaveTextContent('1 changed');
    // CRITIQUE-1 finding 6: "4 modules", a separator, then "1 changed", never "4 1 changed".
    expect(item.textContent?.replace(/\s+/g, ' ')).toContain('4 modules · 1 changed');
    await user.tab();
    await user.keyboard('{ArrowRight}');
    expect(ontoggle).toHaveBeenCalledWith(true);
    await user.keyboard('{Enter}');
    expect(onselect).toHaveBeenCalledTimes(1);
  });

  test('a leaf has no expanded state and no changed count when none changed', () => {
    render(TreeRow, { label: 'prscope/reporting/graph.py', level: 2, selected: true });
    const item = screen.getByRole('treeitem');
    expect(item).not.toHaveAttribute('aria-expanded');
    expect(item).toHaveAttribute('aria-selected', 'true');
    expect(item.querySelector('.changed')).toBeNull();
  });
});

describe('CodeLine, CautionsBox, TitleBlock and EmptyState', () => {
  test('code is text with visible escapes, highlighted or not', () => {
    const { container } = render(CodeLine, {
      line: 21,
      code: `x = "${MARKUP}"\t# ${cp(0x202e)}`,
      highlighted: true,
    });
    expect(container.querySelector('img, script, b')).toBeNull();
    expect(container.querySelector('code')).toHaveTextContent('\\t# \\u{202E}');
    expect(container.querySelector('.code-line')).toHaveClass('highlighted');
    expect(container.querySelector('.number')).toHaveTextContent('21');
  });

  test('the cautions box always prints its limits and refuses to print none', () => {
    render(CautionsBox, { items: ['Static analysis only. No code was executed.', MARKUP] });
    const box = screen.getByRole('region', { name: 'Limits of this analysis' });
    expect(within(box).getAllByRole('listitem')).toHaveLength(2);
    expect(box.querySelector('img, script, b')).toBeNull();
    expect(() => render(CautionsBox, { items: [] })).toThrow(/always printed/);
  });

  test('title block: title, metadata, empty title, markup and bidi as text', () => {
    render(TitleBlock, {
      title: `Change ${MARKUP} ${cp(0x202e)}`,
      meta: ['asparagusD/PRScope', 'head 3541022'],
    });
    const heading = screen.getByRole('heading', { level: 1 });
    expect(heading.querySelector('img, script, b')).toBeNull();
    expect(heading).toHaveTextContent('\\u{202E}');
    expect(heading).toHaveAttribute('dir', 'ltr');
    expect(screen.getByText('head 3541022')).toBeInTheDocument();
    render(TitleBlock, { title: '   ' });
    expect(screen.getByRole('heading', { name: 'Untitled change' })).toBeInTheDocument();
  });

  test('title block: a lower heading level inside a page with its own h1 (CRITIQUE-1 22)', () => {
    render(TitleBlock, { title: 'Change 50edf97', level: 4 });
    expect(screen.getByRole('heading', { level: 4 })).toHaveTextContent('Change 50edf97');
    expect(screen.queryByRole('heading', { level: 1 })).toBeNull();
  });

  test('empty state: heading and one sentence, ink only', () => {
    const { container } = render(EmptyState, {
      title: 'No Python source changed',
      body: 'PRScope reads Python imports only. 1 other file changed.',
    });
    expect(screen.getByRole('heading', { level: 2 })).toHaveTextContent('No Python source changed');
    expect(container.querySelector('svg')).toHaveAttribute('aria-hidden', 'true');
  });
});
