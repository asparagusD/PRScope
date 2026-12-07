<script lang="ts">
  // The explorer (handoff E01-E08): the title block, the toolbar, the Plot or the List with
  // the findings strip above, and the panels around them: findings, test impact and the
  // limits on the left, the score and the inspector on the right at 1440; at 1024 one side
  // column with Impact, Findings and Tests tabs and the limits under them. One state drives
  // every view, kept in the URL fragment so a link can be shared. Nothing goes to storage.
  import { flushSync, tick, untrack } from 'svelte';
  import type { Attachment } from 'svelte/attachments';
  import { MediaQuery } from 'svelte/reactivity';
  import { watchIntent, byPointer } from '$web/motion/intent';
  import { createSequencer, type Sequencer } from '$web/motion/sequencer';
  import { changeTheme } from '$web/motion/theme';
  import { isReduced } from '$web/motion/reduced';
  import { duration, easing } from '$web/motion/tokens';
  import { layoutPlot, type Leg } from '$web/plot/layout';
  import Plot from '$web/plot/Plot.svelte';
  import CautionsBox from '$web/ui/CautionsBox.svelte';
  import Checkbox from '$web/ui/Checkbox.svelte';
  import FilterChip from '$web/ui/FilterChip.svelte';
  import Button from '$web/ui/Button.svelte';
  import { BASES, type Basis } from '$web/ui/marks/basis';
  import Key from '$web/ui/marks/Key.svelte';
  import Popover from '$web/ui/Popover.svelte';
  import SearchField from '$web/ui/SearchField.svelte';
  import SegmentedControl from '$web/ui/SegmentedControl.svelte';
  import Tabs from '$web/ui/Tabs.svelte';
  import TitleBlock from '$web/ui/TitleBlock.svelte';
  import VisuallyHidden from '$web/ui/VisuallyHidden.svelte';
  import FindingsPanel from './FindingsPanel.svelte';
  import FindingsStrip from './FindingsStrip.svelte';
  import KeyPage from './KeyPage.svelte';
  import { scoreModel } from './score';
  import ScorePanel from './ScorePanel.svelte';
  import TestsPanel from './TestsPanel.svelte';
  import Banner from '$web/ui/Banner.svelte';
  import EmptyState from '$web/ui/EmptyState.svelte';
  import PathLabel from '$web/ui/marks/PathLabel.svelte';
  import { plural, visible } from '$web/ui/text';
  import LargeGuide from './LargeGuide.svelte';
  import PrintSummary from './PrintSummary.svelte';
  import SectorPanel from './SectorPanel.svelte';
  import {
    contentState,
    largeGuide,
    notReached,
    openSector,
    plotCaptionParts,
    ringPanel,
  } from './states';
  import RingPanel from './RingPanel.svelte';
  import { limitationLines } from './words';
  import type { View } from './data/view';
  import { courseFor, inspect } from './inspect';
  import { courseParts, courseSteps, framesOf } from './courseMotion';
  import Inspector from './Inspector.svelte';
  import {
    basisCounts,
    LIST_TABS,
    plotInputFor,
    allRows,
    passes,
    testCount,
    type Filters,
    type ListTab,
    type Sort,
  } from './list';
  import ListView from './ListView.svelte';
  import { parseFragment, toFragment, type ExplorerState, type ExplorerView } from './state';

  interface Props {
    view: View;
    /** Keep the state in location.hash (the explorer page); off where the host owns the URL. */
    fragment?: boolean;
    /** The title's heading level: 1 in the explorer page, lower inside another page. */
    titleLevel?: 1 | 2 | 3;
    /** Day · Night in the title block; off where the host page has its own switch (S03). */
    themeToggle?: boolean;
  }

  let { view, fragment = true, titleLevel = 1, themeToggle = true }: Props = $props();

  /** Three columns from 1440 (E01 1440); one side column with tabs below it (E01 1024). */
  const wide = new MediaQuery('min-width: 1440px', false);
  /** Below 1024 the list comes first and the plot follows (E10f, handoff gap 250). */
  const narrow = new MediaQuery('max-width: 1023px', false);
  const shape = $derived(wide.current ? 'wide' : narrow.current ? 'narrow' : 'medium');
  let side = $state<'impact' | 'findings' | 'tests'>('impact');
  let keyOpen = $state(false);
  /** The view the Key page was opened from: Back returns to it (E08b). */
  let keyFrom: ExplorerView = 'plot';
  let theme = $state<'day' | 'night'>(
    typeof document !== 'undefined' &&
      (document.documentElement.dataset['theme'] === 'night' ||
        (document.documentElement.dataset['theme'] !== 'day' &&
          matchMedia('(prefers-color-scheme: dark)').matches))
      ? 'night'
      : 'day',
  );

  /** The plot is laid out at the width it is drawn, never scaled (C10.3 caller's duty). */
  const LARGEST = 720;

  const initial = (): ExplorerState =>
    parseFragment(fragment && typeof location !== 'undefined' ? location.hash : '', view);
  const start = initial();
  let mode = $state<ExplorerView>(start.view);
  let tab = $state<ListTab>(start.tab);
  let sort = $state<Sort | null>(start.sort);
  let hidden = $state<ReadonlySet<Basis>>(start.hidden);
  let tests = $state(start.tests);
  let query = $state(start.query);
  let selected = $state<string | null>(start.selected);
  /** The sounding plays once per load (ADR-0048): not again after a view switch remounts the
   *  plot, and never for a page opened with a selection already in its fragment or in another
   *  view (the score would wait for a sounding that no plot plays). */
  let sounded = $state(start.selected !== null || start.view !== 'plot');
  /** The score assembles once per load, after the sounding (C12.4a). */
  let assembled = $state(false);

  // The course line's motion (C12.3, ADR-0048). A pointer selection draws it; a pointer
  // deselect plays it back at double speed while `retract` keeps its legs drawn; a key, a list
  // row, a finding or a fragment changes it at once. One sequence at a time.
  let root: HTMLElement | null = null;
  let courseMotion = $state(false);
  let retract = $state<readonly Leg[]>([]);
  let sequence: Sequencer | null = null;
  let sequenceKind: 'draw' | 'retract' | null = null;
  /** The selection a running draw belongs to; any other selection stops it. */
  let drawingFor: string | null = null;
  let hintFor = $state<string | null>(null);
  let hintSpent = false;

  /** The first course line of the load carries the hint; once the selection moves on, never
   *  again. Every selection change passes through here. */
  function noteHint(id: string | null) {
    if (hintSpent) {
      if (id !== hintFor) hintFor = null;
      return;
    }
    if (id === null || courseFor(view, layout, id).length === 0) return;
    hintSpent = true;
    hintFor = id;
  }

  /** Every selection change that is not a pointer's on the plot or the inspector: no motion. */
  function setSelection(id: string | null) {
    stopCourse();
    retract = [];
    courseMotion = false;
    noteHint(id);
    selected = id;
  }

  /** Ends the running sequence. The dimming's cross-fade ends with it: a search, filter or key
   *  that changes the marks afterwards changes them at once (C12.7). */
  function stopCourse() {
    sequence?.destroy();
    sequence = null;
    sequenceKind = null;
    drawingFor = null;
    courseMotion = false;
  }

  async function draw(id: string) {
    const before = root ? framesOf(courseParts(root)) : new Map();
    sequence?.interrupt();
    retract = [];
    courseMotion = true;
    drawingFor = id;
    noteHint(id);
    selected = id;
    await tick();
    if (!root || drawingFor !== id) return;
    const next = createSequencer(courseSteps(courseParts(root), before), {
      oncomplete: (direction) => {
        if (direction === 'forward' && sequence === next) stopCourse();
      },
    });
    const previous = sequence;
    sequence = next;
    sequenceKind = 'draw';
    drawingFor = id;
    void next.play();
    // The new animations hold every shared leg where it was, so dropping the old ones is seamless.
    if (previous !== next) previous?.destroy();
  }

  function retractCourse() {
    const legs = course;
    if (!root || legs.length === 0) {
      setSelection(null);
      return;
    }
    let back = sequenceKind === 'draw' ? sequence : null;
    if (!back) {
      stopCourse();
      back = createSequencer(courseSteps(courseParts(root), new Map()));
      back.jump('end');
    }
    sequence = back;
    sequenceKind = 'retract';
    drawingFor = null;
    courseMotion = true;
    retract = legs;
    noteHint(null);
    selected = null;
    const running = back;
    void running.reverse(2).then((arrived) => {
      if (!arrived || sequence !== running) return;
      retract = [];
      stopCourse();
    });
  }

  /** The plot's and the inspector's selection changes, by pointer (motion) or key (at once). */
  function choose(id: string | null, how: 'pointer' | 'key') {
    if (how === 'pointer' && id !== null) {
      void draw(id);
      return;
    }
    if (how === 'pointer') {
      retractCourse();
      return;
    }
    setSelection(id);
  }

  /** The drawer (below 1024) slides in from its edge after a pointer selection, by one Web
   *  Animation on the panel token and curve; a key, or reduced motion, shows it at once. It leaves
   *  at once: Svelte's transition runtime for an exit cost the demo pages 1.35 KB gzip (ADR-0049). */
  const slideIn: Attachment<HTMLDialogElement> = (drawer) =>
    untrack(() => {
      drawer.showModal?.();
      if (!courseMotion || isReduced()) return;
      const slide = drawer.animate(
        [
          { opacity: 0, transform: 'translateX(100%)' },
          { opacity: 1, transform: 'translateX(0%)' },
        ],
        { duration: duration('panel'), easing: easing('drawer').css },
      );
      return () => slide.cancel();
    });

  const motionRoot: Attachment<HTMLElement> = (element) => {
    root = element;
    const unwatch = watchIntent();
    // Focus never falls to the page (WCAG 2.4.3). A control pressed by key (a click with no
    // pointer has detail 0) that goes with what it changed (Back, Clear the selection, Show in
    // list, Show all, Close sector) hands focus to the plot's stop or the List's tab.
    element.addEventListener('click', (event) => {
      // After the click's own handlers and the update they cause (they run later, delegated).
      if (!event.detail)
        setTimeout(() => {
          if (document.activeElement === document.body)
            // In the open drawer, its Clear button: the page behind a modal takes no focus.
            (
              element.querySelector<HTMLElement>('.drawer button') ??
              element.querySelector<HTMLElement>('.plot [tabindex="0"],[role=tab][tabindex="0"]')
            )?.focus();
        });
    });
    return () => {
      unwatch();
      stopCourse();
      root = null;
    };
  };

  let width = $state(0);

  const filters = $derived<Filters>({ hidden, tests, query });
  const current = $derived<ExplorerState>({
    view: mode,
    tab,
    sort,
    hidden,
    tests,
    query,
    selected,
  });
  const size = $derived(width > 0 ? Math.min(width, LARGEST) : LARGEST);
  // The input depends on the report and the filters that change the plotted set, never on size
  // or search, so the band rule chosen for it is reused across a resize (ADR-0057 D).
  const plotInput = $derived(plotInputFor(view, { hidden, tests, query: '' }));
  /** The plot with no sector opened. */
  const closed = $derived(layoutPlot(plotInput, { size, includeTests: tests }));
  /** The opened sector (E09): a selected group opens its sector, and so does a selected module
   *  the plot draws only inside a group (from the list or a link); it stays open while one of
   *  its source modules is selected. Any other selection closes it. */
  let lastOpen: string | null = null;
  const openKey = $derived.by(() => {
    const s = selected ?? '';
    const path = s.slice(2);
    return (lastOpen = s.startsWith('a:')
      ? s.slice(s.indexOf(':', 2) + 1)
      : s.startsWith('m:') && `source:${view.byPath.get(path)?.sector}` === lastOpen
        ? lastOpen
        : s.startsWith('m:')
          ? (closed.aggregates.find((a) => a.ring > 0 && a.members.includes(path))?.sector ?? null)
          : null);
  });
  const layout = $derived(
    openKey ? layoutPlot(plotInput, { size, includeTests: tests, open: openKey }) : closed,
  );
  const states = $derived(contentState(view));
  const guide = $derived(largeGuide(view, layout));
  const sector = $derived(openSector(view, layout, selected));
  /** The ring the plot has pinned (E03); its panel leads the right column at 1440. */
  let pinnedRing = $state<number | null>(null);
  const ring = $derived(ringPanel(view, layout, pinnedRing));
  /** Below 1024 the score sits above the list, so the Impact tab is offered only when it holds
   *  something: an open sector, a note or the large-report guide (C12.8, CRITIQUE-2 #9). */
  const impactShown = $derived(
    !narrow.current ||
      sector !== null ||
      Boolean(guide) ||
      Boolean(states.testsOnly) ||
      Boolean(states.nothingAffected),
  );
  const sideTab = $derived(side === 'impact' && !impactShown ? 'findings' : side);
  const caption = $derived(
    plotCaptionParts(
      layout,
      view.counts.changedPython,
      notReached(view.report),
      states.unparsed.length,
      openKey?.slice(openKey.indexOf(':') + 1),
    ),
  );
  /** Between the caption's counts: the spaces are where a line may break. */
  const SEP = ' · ';
  const inspection = $derived(selected ? inspect(view, selected) : null);
  const course = $derived(selected ? courseFor(view, layout, selected) : []);
  const chips = $derived(basisCounts(view, filters));
  const score = $derived(scoreModel(view.report));
  const limits = $derived(limitationLines(view.report));
  const basesOn = $derived(BASES.length - hidden.size);
  const report = $derived(view.report);
  const short = (sha: string | null) => (sha ? sha.slice(0, 7) : 'none');
  const title = $derived(
    report.pull_request.number !== null
      ? `Pull request #${report.pull_request.number}`
      : `Change ${short(report.pull_request.merge_base)} … ${short(report.pull_request.head)}`,
  );
  const meta = $derived([
    ...(report.pull_request.repository ? [report.pull_request.repository] : []),
    `merge-base ${short(report.pull_request.merge_base)}`,
    `head ${short(report.pull_request.head)}`,
    `${report.stats.modules.toLocaleString('en-US')} modules`,
    `PRScope ${report.tool.version}`,
    `Python ${report.tool.python}`,
  ]);
  const testTotal = $derived(testCount(view, filters));

  // Status (WCAG 4.1.3): a search or filter changes what is shown, not focus, so one polite
  // region counts it, once typing pauses. Only a reader's change speaks: never the load, and
  // never a selection, which announces its own pressed or selected state.
  const shownCount = $derived(BASES.reduce((sum, b) => sum + (hidden.has(b) ? 0 : chips[b]), 0));
  let status = $state('');
  let statusTimer: ReturnType<typeof setTimeout> | undefined;
  function announce() {
    clearTimeout(statusTimer);
    statusTimer = setTimeout(
      () => (status = `${plural(shownCount, 'module', 'modules')} shown`),
      500,
    );
  }

  /** Writes the state into the fragment without adding history entries. */
  const syncFragment: Attachment = () => {
    if (!fragment) return;
    const next = toFragment(current);
    if (next === location.hash || (next === '' && location.hash === '')) return;
    history.replaceState(history.state, '', `${location.pathname}${location.search}${next}`);
  };

  /** A link pasted or edited by hand: read it again, as untrusted as the first one. */
  function onhashchange() {
    if (!fragment || location.hash === toFragment(current)) return;
    const next = initial();
    mode = next.view;
    tab = next.tab;
    sort = next.sort;
    hidden = next.hidden;
    tests = next.tests;
    query = next.query;
    if (next.selected !== selected) setSelection(next.selected);
  }

  /** A filter that hides the selected row clears the selection rather than keep a hidden one. */
  function keepSelection(next: Filters) {
    if (selected === null) return;
    const rows = allRows(view);
    const still = LIST_TABS.some((t) =>
      rows[t].some((row) => row.target === selected && passes(row, t, next)),
    );
    if (!still) setSelection(null);
  }

  function toggleBasis(basis: Basis, shown: boolean) {
    // Replaced, never mutated: the state holds a new read-only set each time.
    const next: ReadonlySet<Basis> = new Set(
      shown ? [...hidden].filter((b) => b !== basis) : [...hidden, basis],
    );
    hidden = next;
    keepSelection({ hidden: next, tests, query });
    announce();
  }

  function setTests(shown: boolean) {
    tests = shown;
    keepSelection({ hidden, tests: shown, query });
    announce();
  }

  /** Theme for this page only: the root's data-theme, never stored. */
  function setTheme(next: string) {
    // One crossfade for a pointer's choice; at once for a key (C12.4d, motion/theme.ts).
    changeTheme(() => {
      theme = next === 'night' ? 'night' : 'day';
      document.documentElement.dataset['theme'] = theme;
      flushSync();
    });
  }

  function select(target: string | null) {
    setSelection(target);
    if (target !== null) side = 'impact';
  }

  /** The strip's "Read the findings": show the findings panel and move focus to it. */
  async function showFindings() {
    side = 'findings';
    await tick();
    document.getElementById('explorer-findings')?.focus();
  }

  /** The inspector's "Show in list": the first table that shows the selected row (E02). */
  function showInList() {
    const rows = allRows(view);
    const shown = LIST_TABS.filter((t) =>
      rows[t].some((row) => row.target === selected && passes(row, t, filters)),
    );
    tab = shown[0] ?? tab;
    sort = null;
    mode = 'list';
  }

  function clearFilters() {
    hidden = new Set();
    tests = true;
    query = '';
    announce();
  }
</script>

<svelte:window {onhashchange} />

{#snippet chipSet()}
  <div class="chips" role="group" aria-label="Show by basis">
    {#each BASES as basis (basis)}
      <FilterChip
        {basis}
        count={chips[basis]}
        pressed={!hidden.has(basis)}
        onchange={(shown) => toggleBasis(basis, shown)}
      />
    {/each}
  </div>
{/snippet}

{#snippet impact()}
  {#if sector}
    <SectorPanel
      {sector}
      onlist={() => {
        query = `${sector.name}/`;
        mode = 'list';
        tab = 'transitive';
        sort = null;
        setSelection(null);
      }}
      onclose={() => setSelection(null)}
    />
  {/if}
  {#if ring && !sector && !inspection}<RingPanel panel={ring} />{/if}
  <!-- E02: a selection's inspector leads the right column, above the score. -->
  {#if wide.current && !sector && inspection}{@render inspector()}{/if}
  {#each [states.testsOnly, states.nothingAffected] as note, i (i)}
    {#if note}
      <section class="note" aria-labelledby="note-{i}">
        <h2 id="note-{i}">{note.title}</h2>
        <p>{visible(note.body)}</p>
      </section>
    {/if}
  {/each}
  {#if !narrow.current}<ScorePanel
      model={score}
      assemble={!assembled}
      go={sounded}
      onassembled={() => (assembled = true)}
    />{/if}
  {#if guide && !wide.current}<LargeGuide {guide} />{/if}
  {#if wide.current && !sector && !inspection && !ring && !states.noPython}{@render inspector()}{/if}
  <!-- E01 1440: with nothing selected, the right column ends with the Key. -->
  {#if wide.current && !sector && !inspection && !ring}<Key level={2} />{/if}
{/snippet}

{#snippet inspector()}
  <Inspector
    {inspection}
    hint={selected !== null && selected === hintFor}
    onclose={(event) => choose(null, event && byPointer(event.currentTarget) ? 'pointer' : 'key')}
    onlist={mode === 'list' ? undefined : showInList}
  />
{/snippet}

{#snippet noPythonView()}
  <p class="caption">
    0 modules plotted · {plural(states.otherFiles.length, 'other file', 'other files')} changed
  </p>
  <div class="no-python">
    <EmptyState
      title="No Python source changed"
      body="This pull request changes no Python files, so there is nothing for an import graph to show. PRScope reads Python imports only; other files are listed below and not read."
    >
      {#snippet action()}
        <ul class="others">
          {#each states.otherFiles as file (file.path)}
            <li><PathLabel path={file.path} fit /> <span>{file.kind}</span></li>
          {/each}
        </ul>
      {/snippet}
    </EmptyState>
  </div>
{/snippet}

{#snippet plotView()}
  <!-- Each count stays on one line: "24 at 7 hops" never breaks (C12.8, CRITIQUE-2 #19). -->
  <!-- With a sector open the line is shorter (E09). On a large report it keeps two lines' height
       (`held`), so the plot does not move under the pointer when a sector opens at 1440. -->
  <p class={['caption', { held: guide }]}>
    {#each caption as part, i (i)}{#if i > 0}{SEP}{/if}<span class="part">{part}</span>{/each}
  </p>
  <Plot
    openSector={openKey}
    {layout}
    notAnalysed={view.report.stats.not_analysed}
    changedCount={view.counts.changedPython}
    {course}
    {retract}
    {courseMotion}
    {query}
    {selected}
    onselect={choose}
    sound={!sounded}
    onsounded={() => (sounded = true)}
    onring={(ring) => (pinnedRing = ring)}
  />
{/snippet}

{#snippet listView()}
  <ListView
    {view}
    {filters}
    {tab}
    {sort}
    {selected}
    ontab={(next) => {
      tab = next;
      sort = null;
    }}
    onsort={(next) => (sort = next)}
    onselect={(target) => setSelection(target)}
    onclearfilters={clearFilters}
    preview={narrow.current ? 9 : undefined}
  />
{/snippet}

{#snippet themeSwitch()}
  <SegmentedControl
    label="Theme"
    options={[
      { value: 'day', label: 'Day' },
      { value: 'night', label: 'Night' },
    ]}
    value={theme}
    onchange={setTheme}
  />
{/snippet}

<div class={['explorer', shape]} {@attach syncFragment} {@attach motionRoot}>
  <TitleBlock {title} {meta} level={titleLevel} actions={themeToggle ? themeSwitch : undefined} />

  {#each states.unparsed as u (u.path)}
    <Banner tone="warning">
      {visible(u.sentence)}
      {#snippet action()}
        <Button variant="secondary" onclick={showFindings}>Show the finding</Button>
      {/snippet}
    </Banner>
  {/each}
  <span role="status"><VisuallyHidden>{status}</VisuallyHidden></span>
  <div class="toolbar" role="group" aria-label="View and filters">
    {#if !narrow.current}
      <SegmentedControl
        label="View"
        options={[
          { value: 'plot', label: 'Plot', icon: 'plot' },
          { value: 'list', label: 'List', icon: 'list' },
        ]}
        value={mode === 'key' ? '' : mode}
        onchange={(value) => (mode = value === 'list' ? 'list' : 'plot')}
      />
    {/if}
    <SearchField
      label="Search paths"
      shortcut
      bind:value={() => query, (next) => ((query = next), announce())}
    />
    {#if wide.current}
      {@render chipSet()}
    {:else}
      <Popover label="Filters" icon="filter" title="Show by basis">
        {@render chipSet()}
      </Popover>
      <span class="bases-on">
        {basesOn === BASES.length
          ? `All ${BASES.length} bases shown`
          : `${basesOn} of ${BASES.length} bases shown`}
      </span>
    {/if}
    <Checkbox checked={tests} onchange={setTests}>
      Show tests <span class="count">
        {testTotal.shown === testTotal.total
          ? testTotal.total
          : `${testTotal.shown} of ${testTotal.total}`}
      </span>
    </Checkbox>
    <div class="key-trigger">
      <Popover label="Key" icon="key" title="Key" wide bind:open={keyOpen}>
        <Key titled={false} level={3} />
        <!-- E08a: "Full key" ends the note, an inline link to the Key page. -->
        <p class="key-note">
          Rings are hops, compressed so deep rings fit. Counts are linear.
          <button
            type="button"
            class="key-link"
            onclick={(event) => {
              // Close the popover itself: it stays in the top layer over the Key page
              // otherwise (G7, E08b); its toggle event sets keyOpen.
              event.currentTarget.closest<HTMLElement>('[popover]')?.hidePopover?.();
              keyFrom = mode;
              mode = 'key';
            }}
          >
            Full key
          </button>
        </p>
      </Popover>
    </div>
  </div>

  {#if states.truncated}
    <Banner tone="info">{states.truncated}</Banner>
  {/if}

  {#if mode === 'key'}
    <KeyPage limitations={limits} onback={() => (mode = keyFrom)} />
  {:else}
    <div class="body">
      {#if wide.current}
        <aside class="left" aria-label="Findings, tests and limits">
          {#if guide}<LargeGuide {guide} />{/if}
          <FindingsPanel {view} onselect={select} />
          <TestsPanel {view} />
          <CautionsBox items={limits} level={2} />
        </aside>
      {/if}
      <div class="main" bind:clientWidth={width}>
        <FindingsStrip {view} onshow={showFindings} />
        {#if narrow.current}
          <ScorePanel
            model={score}
            assemble={!assembled}
            go={sounded}
            onassembled={() => (assembled = true)}
          />
          {@render listView()}
          <section class="plot-section" aria-labelledby="plot-section-title">
            <h2 id="plot-section-title">Plot</h2>
            <!-- No "select a mark": on a touch screen the plot only shows (ADR-0053). -->
            <p class="lede">The same modules, by hops from the change.</p>
            {#if states.noPython}{@render noPythonView()}{:else}{@render plotView()}{/if}
          </section>
        {:else if mode === 'plot' && states.noPython}
          {@render noPythonView()}
        {:else if mode === 'plot'}
          {@render plotView()}
        {:else}
          {@render listView()}
        {/if}
      </div>
      <aside class="side" aria-label="Impact, findings and tests">
        {#if wide.current}
          {@render impact()}
        {:else if inspection && !narrow.current}
          <!-- E02 1024: the selection takes the side column; the tabs come back when it clears. -->
          {@render inspector()}
          <CautionsBox items={limits} level={2} />
        {:else}
          <Tabs
            label="Side panels"
            tabs={[
              ...(impactShown ? [{ id: 'impact', label: 'Impact' }] : []),
              { id: 'findings', label: 'Findings', count: view.report.findings.length },
              { id: 'tests', label: 'Tests', count: view.counts.relatedTests },
            ]}
            value={sideTab}
            onchange={(id) =>
              (side = id === 'findings' ? 'findings' : id === 'tests' ? 'tests' : 'impact')}
          >
            {#snippet panel(t)}
              {#if t.id === 'impact'}
                {@render impact()}
              {:else if t.id === 'findings'}
                <FindingsPanel {view} onselect={select} level={3} />
              {:else}
                <TestsPanel {view} level={3} />
              {/if}
            {/snippet}
          </Tabs>
          <CautionsBox items={limits} level={2} />
        {/if}
      </aside>
    </div>
    <PrintSummary {view} {score} />
    {#if narrow.current && inspection}
      <!-- Below 1024 the inspector is a modal drawer: a native dialog, so the page behind is
           inert, focus moves in, and Escape closes it and returns focus (G7 round 16). -->
      <dialog
        class="drawer"
        aria-label="Selected module"
        {@attach slideIn}
        onclose={() => choose(null, 'key')}
      >
        {@render inspector()}
      </dialog>
    {/if}
  {/if}
</div>

<style>
  .explorer {
    display: grid;
    gap: var(--space-16);
    min-inline-size: 0;
  }

  .toolbar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-8) var(--space-16);
    padding-block-end: var(--space-12);
    border-block-end: var(--border-hairline) solid var(--rule);
  }

  .chips {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-8);
  }

  .key-trigger {
    margin-inline-start: auto;
  }

  .count,
  .bases-on {
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
    color: var(--text-secondary);
  }

  .key-note {
    margin: var(--space-8) 0 0;
    font-size: var(--type-micro-size);
    line-height: var(--type-micro-line);
    color: var(--text-secondary);
  }

  .key-link {
    padding: 0;
    border: 0;
    background: none;
    color: var(--text);
    font: inherit;
    text-decoration: underline;
    cursor: pointer;
  }

  .key-link:focus-visible {
    outline: var(--focus-width) solid var(--focus);
    outline-offset: var(--focus-offset);
  }

  /* C03 "Text link": hover is a 2 px underline, active the body ink (G7 round 17). */
  @media (hover: hover) and (pointer: fine) {
    .key-link:hover {
      text-decoration-thickness: var(--space-2);
    }
  }

  .key-link:active {
    color: var(--text-body);
  }

  .body {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: var(--space-24);
    align-items: start;
  }

  /* E01 1024: the plot and one scrolling side column. */
  @media (min-width: 1024px) {
    .medium .body {
      grid-template-columns: minmax(0, 1fr) calc(var(--space-96) * 4);
    }

    /* E01 1024 draws no counts line over the plot: it goes under it, so the plot starts under
       the toolbar and fits the window (G7). */
    .medium .main > .caption {
      order: 1;
    }

    .medium .side {
      position: sticky;
      inset-block-start: var(--space-16);
      max-block-size: calc(100vh - var(--space-32));
      overflow-y: auto;
      overscroll-behavior: contain;
      /* Room on the start side, given back by the margin: a scroller clips what hangs past its
         edge, so a hanging ghost button and a focus ring there stay whole (C12.8). */
      margin-inline-start: calc(var(--space-12) * -1);
      padding-inline: var(--space-12) var(--space-4);
    }
  }

  /* E01 1440: findings, tests and limits; the plot; the score and the inspector. */
  .wide .body {
    grid-template-columns:
      calc(var(--space-96) * 3.125) minmax(0, 1fr)
      calc(var(--space-96) * 3.5);
  }

  /* The plot and the score stay in view while the long left column (findings, tests, limits)
     scrolls, as the 1024 side column does (C12.8, CRITIQUE-2 #48). The right column scrolls on
     its own when a selection makes it taller than the window. */
  .wide .main,
  .wide .side {
    position: sticky;
    inset-block-start: var(--space-16);
  }

  .wide .side {
    max-block-size: calc(100vh - var(--space-32));
    overflow-y: auto;
    overscroll-behavior: contain;
    /* Room on the start side, given back by the margin, for hanging buttons and focus rings. */
    margin-inline-start: calc(var(--space-12) * -1);
    padding-inline: var(--space-12) var(--space-4);
  }

  .main,
  .left,
  .side {
    display: grid;
    gap: var(--space-24);
    align-content: start;
    min-inline-size: 0;
  }

  .main {
    gap: var(--space-12);
  }

  .plot-section {
    display: grid;
    gap: var(--space-8);
    min-inline-size: 0;
    padding-block-start: var(--space-12);
    border-block-start: var(--border-hairline) solid var(--rule);
  }

  .plot-section h2 {
    margin: 0;
    font-family: var(--font-lettering);
    font-size: var(--type-body-size);
    line-height: var(--type-body-line);
    font-weight: var(--weight-semibold);
  }

  /* Below 1024: the inspector as a drawer over the page, modal: the page behind is inert and
     under a scrim; its Clear button and Escape clear the selection. */
  .drawer {
    position: fixed;
    inset-block: 0;
    inset-inline-end: 0;
    z-index: 2;
    inline-size: min(100vw, calc(var(--space-96) * 4));
    overflow-y: auto;
    overscroll-behavior: contain;
    padding: var(--space-16);
    border-inline-start: var(--border-hairline) solid var(--border-strong-color);
    background: var(--surface);
    box-shadow: var(--shadow);
    /* A dialog's own defaults, undone: it is a full-height sheet at the page's end edge. */
    inset-inline-start: auto;
    block-size: 100%;
    max-block-size: 100%;
    max-inline-size: 100%;
    margin: 0;
    border-block: 0;
    border-inline-end: 0;
    color: inherit;
  }

  .drawer::backdrop {
    background: var(--scrim);
  }

  /* Print: the title block and the one-page summary only (PrintSummary). */
  @media print {
    .toolbar,
    .body,
    .drawer,
    .explorer > :global(.banner),
    .explorer :global(.title-block .actions) {
      display: none;
    }
  }

  .caption {
    margin: 0;
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
    line-height: var(--type-micro-line);
    color: var(--text-secondary);
  }

  .caption .part {
    white-space: nowrap;
  }

  .caption.held {
    min-block-size: calc(2 * var(--type-micro-line));
  }

  /* A sentence, so the lettering face; mono is for data such as the counts line above
     (C12.8, CRITIQUE-2 #17). */
  .lede {
    margin: 0;
    font-family: var(--font-lettering);
    font-size: var(--type-small-size);
    line-height: var(--type-small-line);
    color: var(--text-secondary);
  }

  /* A square frame, as the plot's sheet (E10a). */
  .no-python {
    display: grid;
    place-items: center;
    aspect-ratio: 1;
    max-block-size: calc(var(--space-96) * 7.5);
    padding: var(--space-24);
    border: var(--border-hairline) solid var(--rule);
  }

  .others {
    display: grid;
    gap: var(--space-4);
    margin: 0;
    padding: 0;
    list-style: none;
    font-size: var(--type-micro-size);
  }

  .others li {
    display: flex;
    gap: var(--space-8);
    min-inline-size: 0;
  }

  .others span {
    flex: none;
    color: var(--text-secondary);
  }

  .note {
    display: grid;
    gap: var(--space-4);
    padding-block-start: var(--space-12);
    border-block-start: var(--border-hairline) solid var(--rule);
  }

  .note h2 {
    margin: 0;
    font-family: var(--font-lettering);
    font-size: var(--type-body-size);
    line-height: var(--type-body-line);
    font-weight: var(--weight-semibold);
  }

  .note p {
    margin: 0;
    font-size: var(--type-small-size);
    line-height: var(--type-small-line);
    color: var(--text-body);
  }
</style>
