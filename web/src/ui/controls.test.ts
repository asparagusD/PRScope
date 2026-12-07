import { render, screen, within } from '@testing-library/svelte';
import userEvent from '@testing-library/user-event';
import { createRawSnippet } from 'svelte';
import { describe, expect, test, vi } from 'vitest';
import Button from './Button.svelte';
import Checkbox from './Checkbox.svelte';
import FilterChip from './FilterChip.svelte';
import { BASES } from './marks/basis';
import SearchField from './SearchField.svelte';
import SegmentedControl from './SegmentedControl.svelte';
import Switch from './Switch.svelte';
import Tabs from './Tabs.svelte';

const text = (value: string) => createRawSnippet(() => ({ render: () => `<span>${value}</span>` }));

describe('Button', () => {
  test.each(['primary', 'secondary', 'ghost'] as const)(
    '%s: default, disabled, loading',
    (variant) => {
      const onclick = vi.fn();
      const { rerender } = render(Button, { variant, onclick, children: text('Show in list') });
      const button = screen.getByRole('button', { name: 'Show in list' });
      expect(button).toHaveClass('button', variant);
      expect(button).toHaveAttribute('type', 'button');
      button.click();
      expect(onclick).toHaveBeenCalledTimes(1);

      rerender({ variant, onclick, loading: true, children: text('Show in list') });
      expect(button).toHaveAttribute('aria-busy', 'true');
      expect(button.querySelector('.spinner')).not.toBeNull();
      button.click();
      expect(onclick).toHaveBeenCalledTimes(1);

      rerender({ variant, onclick, disabled: true, children: text('Show in list') });
      expect(button).toBeDisabled();
    },
  );

  test('an icon button is named by its label and needs one', () => {
    render(Button, { variant: 'icon', icon: 'close', label: 'Close' });
    const button = screen.getByRole('button', { name: 'Close' });
    expect(button.querySelector('[data-icon="close"]')).not.toBeNull();
    expect(() => render(Button, { variant: 'icon', icon: 'close' })).toThrow(/label/);
  });

  test('loading keeps the width: the spinner covers the content, which stays in place', () => {
    const { rerender, container } = render(Button, { children: text('Show in list') });
    const content = container.querySelector('.content');
    expect(content?.textContent?.trim()).toBe('Show in list');
    rerender({ loading: true, children: text('Show in list') });
    // The same content box, still holding the label, so the button cannot change width.
    expect(container.querySelector('.content')).toBe(content);
    expect(content?.textContent?.trim()).toBe('Show in list');
    const busy = container.querySelector('.busy');
    expect(busy?.querySelector('.spinner')).not.toBeNull();
    expect(content?.contains(busy ?? null)).toBe(false);
  });

  test('a confirmation stacks both labels, so the width holds; only one is named', async () => {
    const props = { icon: 'copy' as const, confirmLabel: 'Copied', children: text('Copy path') };
    const { rerender, container } = render(Button, props);
    expect(screen.getByRole('button', { name: 'Copy path' })).toBeInTheDocument();
    const layers = container.querySelectorAll('.layer');
    expect(layers).toHaveLength(2);
    await rerender({ ...props, confirmed: true });
    expect(screen.getByRole('button', { name: 'Copied' })).toBeInTheDocument();
    expect(container.querySelectorAll('.layer')).toHaveLength(2);
    expect(container.querySelector('.layer [data-icon="check"]')).not.toBeNull();
  });

  test('Enter and Space press it from the keyboard', async () => {
    const user = userEvent.setup();
    const onclick = vi.fn();
    render(Button, { onclick, icon: 'copy', children: text('Copy path') });
    await user.tab();
    expect(screen.getByRole('button')).toHaveFocus();
    await user.keyboard('{Enter}');
    await user.keyboard(' ');
    expect(onclick).toHaveBeenCalledTimes(2);
  });
});

describe('SegmentedControl', () => {
  const plot = { value: 'plot', label: 'Plot', icon: 'plot' as const };
  const listOption = { value: 'list', label: 'List', icon: 'list' as const };
  const options = [plot, listOption];

  test('a named group of pressed buttons; one is pressed', async () => {
    const user = userEvent.setup();
    const onchange = vi.fn();
    render(SegmentedControl, { label: 'View', options, value: 'plot', onchange });
    expect(screen.getByRole('group', { name: 'View' })).toBeInTheDocument();
    const plot = screen.getByRole('button', { name: 'Plot' });
    const list = screen.getByRole('button', { name: 'List' });
    expect(plot).toHaveAttribute('aria-pressed', 'true');
    expect(list).toHaveAttribute('aria-pressed', 'false');
    await user.tab();
    await user.tab();
    expect(list).toHaveFocus();
    await user.keyboard(' ');
    expect(onchange).toHaveBeenCalledWith('list');
    expect(list).toHaveAttribute('aria-pressed', 'true');
  });

  test('disabled and loading segments', () => {
    const onchange = vi.fn();
    render(SegmentedControl, {
      label: 'View',
      options: [plot, { ...listOption, disabled: true }],
      value: 'plot',
      onchange,
    });
    expect(screen.getByRole('button', { name: 'List' })).toBeDisabled();
    const busy = render(SegmentedControl, {
      label: 'View 2',
      options,
      value: 'plot',
      loading: 'list',
      onchange,
    });
    const list = within(busy.container).getByRole('button', { name: 'List' });
    expect(list).toHaveAttribute('aria-busy', 'true');
    list.click();
    expect(onchange).not.toHaveBeenCalled();
  });
});

describe('Tabs (APG, automatic activation)', () => {
  const tabs = [
    { id: 'impact', label: 'Impact', count: 29 },
    { id: 'findings', label: 'Findings', count: 0, loading: true },
    { id: 'skip', label: 'Skipped', disabled: true },
    { id: 'tests', label: 'Tests', count: 55 },
  ];
  const panel = createRawSnippet((tab: () => { label: string }) => ({
    render: () => `<p>${tab().label} panel</p>`,
  }));

  test('roles, names, counts and one tab in the Tab sequence', () => {
    render(Tabs, { label: 'Dependents', tabs, value: 'impact', panel });
    const list = screen.getByRole('tablist', { name: 'Dependents' });
    const all = screen.getAllByRole('tab');
    expect(all.map((t) => t.getAttribute('tabindex'))).toEqual(['0', '-1', '-1', '-1']);
    expect(all[0]).toHaveAttribute('aria-selected', 'true');
    expect(all[1]).toHaveTextContent(/^Findings\s*0$/);
    expect(all[1]).toHaveAttribute('aria-busy', 'true');
    expect(all[2]).toBeDisabled();
    expect(list).toBeInTheDocument();
    const shown = screen.getByRole('tabpanel', { name: /Impact/ });
    expect(shown).toHaveTextContent('Impact panel');
    expect(all[0]).toHaveAttribute('aria-controls', shown.id);
  });

  test('arrows move and select, wrap, skip disabled tabs; Home and End jump', async () => {
    const user = userEvent.setup();
    const onchange = vi.fn();
    render(Tabs, { label: 'Dependents', tabs, value: 'impact', panel, onchange });
    await user.tab();
    expect(screen.getByRole('tab', { name: /Impact/ })).toHaveFocus();
    await user.keyboard('{ArrowRight}');
    expect(screen.getByRole('tab', { name: /Findings/ })).toHaveFocus();
    await user.keyboard('{ArrowRight}');
    expect(screen.getByRole('tab', { name: /Tests/ })).toHaveFocus();
    expect(screen.getByRole('tab', { name: /Tests/ })).toHaveAttribute('aria-selected', 'true');
    await user.keyboard('{ArrowRight}');
    expect(screen.getByRole('tab', { name: /Impact/ })).toHaveFocus();
    await user.keyboard('{ArrowLeft}');
    expect(screen.getByRole('tab', { name: /Tests/ })).toHaveFocus();
    await user.keyboard('{Home}');
    expect(screen.getByRole('tab', { name: /Impact/ })).toHaveFocus();
    await user.keyboard('{End}');
    expect(screen.getByRole('tabpanel', { name: /Tests/ })).toHaveTextContent('Tests panel');
    expect(onchange.mock.calls.map(([id]) => id)).toEqual([
      'findings',
      'tests',
      'impact',
      'tests',
      'impact',
      'tests',
    ]);
    await user.tab();
    expect(screen.getByRole('tabpanel', { name: /Tests/ })).toHaveFocus();
  });
});

describe('SearchField', () => {
  test('a labelled search box; Escape clears, then leaves', async () => {
    const user = userEvent.setup();
    const oninput = vi.fn();
    render(SearchField, { label: 'Search modules', oninput });
    const box = screen.getByRole('searchbox', { name: 'Search modules' });
    await user.click(box);
    await user.keyboard('graph');
    expect(box).toHaveValue('graph');
    expect(oninput).toHaveBeenLastCalledWith('graph');
    await user.keyboard('{Escape}');
    expect(box).toHaveValue('');
    expect(box).toHaveFocus();
    await user.keyboard('{Escape}');
    expect(box).not.toHaveFocus();
  });

  test('"/" focuses it from anywhere but another text field', async () => {
    const user = userEvent.setup();
    render(SearchField, { label: 'Search modules', shortcut: true });
    const box = screen.getByRole('searchbox');
    expect(box).toHaveAttribute('aria-keyshortcuts', '/');
    await user.keyboard('/');
    expect(box).toHaveFocus();
    expect(box).toHaveValue('');
  });

  test('disabled and loading', () => {
    const { container, rerender } = render(SearchField, { label: 'Search', disabled: true });
    expect(screen.getByRole('searchbox')).toBeDisabled();
    rerender({ label: 'Search', loading: true, shortcut: true });
    expect(container.querySelector('label')).toHaveAttribute('aria-busy', 'true');
    expect(container.querySelector('.spinner')).not.toBeNull();
    expect(container.querySelector('kbd')).toBeNull();
  });
});

describe('Checkbox and Switch', () => {
  test('a native checkbox: Space toggles it', async () => {
    const user = userEvent.setup();
    const onchange = vi.fn();
    render(Checkbox, { onchange, children: text('Show tests') });
    const box = screen.getByRole('checkbox', { name: 'Show tests' });
    await user.tab();
    await user.keyboard(' ');
    expect(box).toBeChecked();
    expect(onchange).toHaveBeenCalledWith(true);
  });

  test('checkbox disabled and loading', () => {
    const { container } = render(Checkbox, { checked: true, loading: true, children: text('A') });
    expect(container.querySelector('input')).toHaveAttribute('aria-busy', 'true');
    expect(container.querySelector('.spinner')).not.toBeNull();
    render(Checkbox, { disabled: true, children: text('B') });
    expect(screen.getByRole('checkbox', { name: 'B' })).toBeDisabled();
  });

  test('a switch: role, name, Enter and Space toggle it', async () => {
    const user = userEvent.setup();
    const onchange = vi.fn();
    render(Switch, { onchange, children: text('Tests') });
    const sw = screen.getByRole('switch', { name: 'Tests' });
    expect(sw).toHaveAttribute('aria-checked', 'false');
    await user.tab();
    await user.keyboard('{Enter}');
    expect(sw).toHaveAttribute('aria-checked', 'true');
    await user.keyboard(' ');
    expect(onchange.mock.calls).toEqual([[true], [false]]);
  });

  test('switch disabled and loading', () => {
    const onchange = vi.fn();
    render(Switch, { checked: true, loading: true, onchange, children: text('L') });
    const sw = screen.getByRole('switch', { name: 'L' });
    sw.click();
    expect(onchange).not.toHaveBeenCalled();
    expect(sw).toHaveAttribute('aria-busy', 'true');
    render(Switch, { disabled: true, children: text('D') });
    expect(screen.getByRole('switch', { name: 'D' })).toBeDisabled();
  });
});

describe('FilterChip', () => {
  test.each(BASES)('%s: pattern, word, count and pressed state', async (basis) => {
    const user = userEvent.setup();
    const onchange = vi.fn();
    render(FilterChip, { basis, count: 0, onchange });
    const chip = screen.getByRole('button');
    expect(chip).toHaveAttribute('aria-pressed', 'true');
    expect(chip).toHaveTextContent('0');
    expect(chip.querySelector('svg.line-style')).toHaveAttribute('data-basis', basis);
    await user.click(chip);
    expect(chip).toHaveAttribute('aria-pressed', 'false');
    expect(onchange).toHaveBeenCalledWith(false);
  });

  test('disabled and loading; a missing basis fails loudly', () => {
    render(FilterChip, { basis: 'heuristic', count: 2, disabled: true });
    expect(screen.getByRole('button')).toBeDisabled();
    const onchange = vi.fn();
    const busy = render(FilterChip, { basis: 'conditional', count: 2, loading: true, onchange });
    within(busy.container)
      .getByRole('button', { name: /Conditional/ })
      .click();
    expect(onchange).not.toHaveBeenCalled();
    expect(() => render(FilterChip, { basis: undefined as never, count: 1 })).toThrow(/basis/);
  });
});
