// @vitest-environment node
// Surfaces print on the server with no JavaScript: the site renders title blocks, cautions,
// banners, rows and empty states statically.
import { createRawSnippet } from 'svelte';
import { render } from 'svelte/server';
import { expect, test } from 'vitest';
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

const html = (markup: string) => createRawSnippet(() => ({ render: () => markup }));

test('every surface renders on the server, escaped', () => {
  const bodies = [
    render(TitleBlock, { props: { title: '<b>x</b>', meta: ['head 3541022'] } }).body,
    render(CautionsBox, { props: { items: ['Static analysis only.'] } }).body,
    render(Banner, { props: { tone: 'warning', children: html('<span>w</span>') } }).body,
    render(EmptyState, { props: { title: 'No Python source changed', body: 'One file.' } }).body,
    render(CodeLine, { props: { line: 21, code: '<script>x</script>' } }).body,
    render(TableRow, {
      props: {
        path: 'a/<i>b</i>.py',
        hops: 2,
        basis: 'conditional',
        via: { path: 'c.py', line: 3 },
      },
    }).body,
    render(TreeRow, { props: { label: 'pkg/', level: 1, count: 2, expanded: true } }).body,
    render(Toast, { props: { message: 'Path copied' } }).body,
    render(Tooltip, { props: { text: 'graph.py', children: html('<button>t</button>') } }).body,
    render(Popover, {
      props: { label: 'Filter', title: 'Filter by basis', children: html('<p>c</p>') },
    }).body,
    render(Dialog, { props: { title: 'Download?', actions: html('<button>OK</button>') } }).body,
  ];
  const all = bodies.join('\n');
  expect(all).not.toMatch(/<b>x<\/b>|<script>x|<i>b<\/i>/);
  expect(all).toContain('&lt;b>x&lt;/b>');
  expect(all).toContain('popovertarget=');
  expect(all).toContain('role="treeitem"');
  expect(all).toContain('Limits of this analysis');
});
