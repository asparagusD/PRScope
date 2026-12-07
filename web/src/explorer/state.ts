// The explorer's shareable state, kept in the URL fragment and nowhere else (no storage): the
// view, the list's tab and sort, the filters and the selection. The fragment is untrusted
// input: every field is checked against a closed set or against the report, and anything
// else falls back to its default, so a hand-made link can only choose among real states.
import { DEFAULTS } from '$web/plot/layout';
import { BASES, isBasis, type Basis } from '$web/ui/marks/basis';
import type { View } from './data/view';
import { allRows, DEFAULT_SORT, LIST_TABS, type ListTab, type Sort, type SortKey } from './list';

export type ExplorerView = 'plot' | 'list' | 'key';

export interface ExplorerState {
  readonly view: ExplorerView;
  readonly tab: ListTab;
  /** Null: the tab's default sort. */
  readonly sort: Sort | null;
  readonly hidden: ReadonlySet<Basis>;
  readonly tests: boolean;
  readonly query: string;
  readonly selected: string | null;
}

export const DEFAULT_STATE: ExplorerState = {
  view: 'plot',
  tab: 'direct',
  sort: null,
  hidden: new Set(),
  // Tests start hidden: E01's calm view is the first one (G7).
  tests: false,
  query: '',
  selected: null,
};

const SORT_KEYS: readonly SortKey[] = [
  'path',
  'hops',
  'basis',
  'via',
  'origin',
  'change',
  'severity',
];
/** A query longer than any path the schema allows matches nothing; it is cut, not refused. */
const MAX_QUERY = 1024;

const isTab = (value: string | null): value is ListTab =>
  value !== null && (LIST_TABS as readonly string[]).includes(value);

/** Reads a fragment ("#view=list&tab=tests"). A selection must be one some row can make. */
export function parseFragment(fragment: string, view: View): ExplorerState {
  const params = new URLSearchParams(fragment.replace(/^#/, ''));
  const get = (name: string) => params.get(name);
  const viewName = get('view');
  const tab = get('tab');
  const sortText = get('sort');
  const [sortKey, sortDir] = (sortText ?? '').split('-');
  const dir = sortDir === 'asc' || sortDir === 'desc' ? sortDir : null;
  const sort: Sort | null =
    dir !== null && SORT_KEYS.includes(sortKey as SortKey)
      ? { key: sortKey as SortKey, dir }
      : null;
  const hidden = new Set((get('hide') ?? '').split(',').filter(isBasis));
  const selected = get('sel');
  return {
    view: viewName === 'list' || viewName === 'key' ? viewName : 'plot',
    tab: isTab(tab) ? tab : DEFAULT_STATE.tab,
    sort,
    hidden,
    tests: get('tests') === '1',
    query: (get('q') ?? '').slice(0, MAX_QUERY),
    selected: selected !== null && knownId(view, selected) ? selected : null,
  };
}

/** A plot group's id, "a:<ring>:source:<sector>": a link opens its sector (E09). */
const GROUP = /^a:([1-9]\d*):source:(.+)$/;

/** A list row's target, or a group the report holds: a source module of that sector at that
 *  ring (rings past the last merge into it, as the plot draws them). */
function knownId(view: View, id: string): boolean {
  const group = GROUP.exec(id);
  if (group)
    return view.rings.some((r) =>
      r.modules.some(
        (m) =>
          !m.changed &&
          m.role !== 'test' &&
          m.sector === group[2] &&
          String(Math.min(r.hops, DEFAULTS.maxRings)) === group[1],
      ),
    );
  const rows = allRows(view);
  return LIST_TABS.some((tab) => rows[tab].some((row) => row.target === id));
}

/** Writes only what differs from the defaults, in a fixed order, so equal states give equal
 *  links. Returns "" for the default state. */
export function toFragment(state: ExplorerState): string {
  const params = new URLSearchParams();
  if (state.view !== DEFAULT_STATE.view) params.set('view', state.view);
  if (state.tab !== DEFAULT_STATE.tab) params.set('tab', state.tab);
  const fallback = DEFAULT_SORT[state.tab];
  if (state.sort && (state.sort.key !== fallback.key || state.sort.dir !== fallback.dir))
    params.set('sort', `${state.sort.key}-${state.sort.dir}`);
  const hidden = BASES.filter((basis) => state.hidden.has(basis));
  if (hidden.length > 0) params.set('hide', hidden.join(','));
  if (state.tests) params.set('tests', '1');
  if (state.query !== '') params.set('q', state.query);
  if (state.selected !== null) params.set('sel', state.selected);
  const text = params.toString();
  return text === '' ? '' : `#${text}`;
}
