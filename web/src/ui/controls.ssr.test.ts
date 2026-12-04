// @vitest-environment node
// Controls print on the server too (the Astro site renders some statically, with no JS).
import { createRawSnippet } from 'svelte';
import { render } from 'svelte/server';
import { expect, test } from 'vitest';
import Button from './Button.svelte';
import Checkbox from './Checkbox.svelte';
import FilterChip from './FilterChip.svelte';
import SearchField from './SearchField.svelte';
import SegmentedControl from './SegmentedControl.svelte';
import Switch from './Switch.svelte';
import Tabs from './Tabs.svelte';

const text = (value: string) => createRawSnippet(() => ({ render: () => `<span>${value}</span>` }));

test('every control renders on the server in its stated state', () => {
  expect(render(Button, { props: { variant: 'primary', children: text('Go') } }).body).toContain(
    'class="button primary',
  );
  expect(render(Button, { props: { loading: true, children: text('Go') } }).body).toContain(
    'aria-busy="true"',
  );
  const seg = render(SegmentedControl, {
    props: {
      label: 'Theme',
      options: [
        { value: 'day', label: 'Day' },
        { value: 'night', label: 'Night' },
      ],
      value: 'night',
    },
  }).body;
  expect(seg.match(/aria-pressed="true"/g)).toHaveLength(1);
  expect(seg.slice(seg.indexOf('aria-pressed="true"')).split('</button>')[0]).toContain('Night');
  const tabs = render(Tabs, {
    props: {
      label: 'Impact',
      tabs: [
        { id: 'a', label: 'Direct', count: 29 },
        { id: 'b', label: 'Transitive', count: 8 },
      ],
      value: 'b',
      panel: createRawSnippet(() => ({ render: () => '<p>panel</p>' })),
    },
  }).body;
  expect(tabs.match(/role="tabpanel"/g)).toHaveLength(2);
  expect(tabs.match(/hidden/g)).toHaveLength(1);
  expect(
    render(SearchField, { props: { label: 'Search modules', disabled: true } }).body,
  ).toContain('disabled');
  expect(
    render(Checkbox, { props: { checked: true, children: text('Show tests') } }).body,
  ).toContain('checked');
  expect(render(Switch, { props: { checked: true, children: text('Tests') } }).body).toContain(
    'aria-checked="true"',
  );
  expect(render(FilterChip, { props: { basis: 'conditional', count: 2 } }).body).toContain(
    'data-basis="conditional"',
  );
});
