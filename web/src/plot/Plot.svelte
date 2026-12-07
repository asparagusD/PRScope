<script lang="ts">
  // The Soundings plot (ADR-0014, handoff E01, E03, E04, E09): draws a layout's data and nothing
  // else. Every position comes from layoutPlot() or anchorsFor(); this file computes none
  // (plot-boundary.test.ts). It renders on the server as well, so the site can print a plot
  // with no JavaScript.
  //
  // Interaction (C10.3b): the plot is one tab stop with a roving focus (keyboard.ts). Hover or
  // keyboard focus shows a tooltip; click, Enter or Space selects; Escape clears. A ring's label
  // is a stop too: focusing it emphasises its band, and Enter pins the emphasis. Selection and
  // focus are separate marks, both ink, never magenta. Roving focus never animates.
  //
  // The sounding (C12.2, ADR-0048): with `sound`, the plot appears once, ring by ring in hop
  // order (sounding.ts); every layer of ring k carries data-sound="k". Any pointer, key or wheel
  // input skips to the end; it never replays on a new layout, and the server render is complete.
  //
  // The course line (C12.3): each leg is drawn through its own mask, a solid copy of the leg that
  // the explorer's sequence draws by stroke-dashoffset (data-leg-reveal), so a dashed leg is
  // dashed from its first pixel. `retract` holds legs that play back after a deselect; they dim
  // nothing. With `courseMotion` the marks' dimming cross-fades; without it, it is instant.
  import { onDestroy, tick, untrack } from 'svelte';
  import type { Attachment } from 'svelte/attachments';
  import { byPointer, watchIntent } from '$web/motion/intent';
  import { createSequencer } from '$web/motion/sequencer';
  import { duration } from '$web/motion/tokens';
  import { lineStroke } from '$web/ui/marks/geometry';
  import HatchPattern from '$web/ui/marks/HatchPattern.svelte';
  import NodeGlyph from '$web/ui/marks/NodeGlyph.svelte';
  import { cssPx } from '$web/ui/position';
  import { visible } from '$web/ui/text';
  import { anchorsFor, barKey } from './anchors';
  import { courseBoxes, courseOf, onCourse, yielding } from './course';
  import { aggregateId, markId, move, ringId, stopsOf } from './keyboard';
  import {
    overlaps,
    placeLabels,
    type Aggregate,
    type Layout,
    type Leg,
    type Mark,
    type RingBand,
  } from './layout';
  import { aggregateName, markName, ringName, summaryOf } from './names';
  import PlotTooltip from './PlotTooltip.svelte';
  import { soundingOrder, soundingSteps } from './sounding';

  interface Props {
    layout: Layout;
    /** Python files the analysis could not parse: drawn as a named place, never left blank. */
    notAnalysed: number;
    /** Changed Python files, for the centre caption and the summary. */
    changedCount: number;
    /** The selected stop's id (m:path, a:ring:sector), or null. */
    selected?: string | null;
    /** `how`: 'pointer' only for a click a pointer made (motion/intent.ts); else 'key'. */
    onselect?: (id: string | null, how: 'pointer' | 'key') => void;
    /** The selected module's course line (inspect.ts courseFor); empty when nothing is. */
    course?: readonly Leg[];
    /** Legs still drawn while they play back after a deselect; they dim nothing. */
    retract?: readonly Leg[];
    /** The course line is changing by motion: the dimming cross-fades with it. */
    courseMotion?: boolean;
    /** The explorer's search: marks whose path does not contain it are dimmed, never moved
     *  or removed, so the sheet keeps its shape while typing. Compared case-insensitively. */
    query?: string;
    /** An opened sector's key ("source:pkg7"): named "(open)", its bounds ruled in (E09). */
    openSector?: string | null;
    /** Play the sounding once, on mount (the explorer's first paint only). */
    sound?: boolean;
    /** Called once when the sounding ends: finished, skipped or with reduced motion. */
    onsounded?: () => void;
    /** The pinned ring changed (E03): its number, or null when unpinned. */
    onring?: (ring: number | null) => void;
  }

  let {
    layout,
    notAnalysed,
    changedCount,
    selected = $bindable(null),
    onselect,
    course = [],
    retract = [],
    courseMotion = false,
    query = '',
    openSector = null,
    sound = false,
    onsounded,
    onring,
  }: Props = $props();

  const id = $props.id();
  const anchors = $derived(anchorsFor(layout, openSector));
  const labelAt = $derived(new Map(anchors.ringLabels.map((l) => [l.ring, l])));
  const barAt = $derived(new Map(anchors.bars.map((b) => [b.key, b])));
  const focusAt = $derived(new Map(anchors.aggregateFocus.map((f) => [f.key, f])));
  const ringLabelOf = $derived(new Map(layout.rings.map((band) => [band.ring, band.label])));
  const stops = $derived(stopsOf(layout));
  const summary = $derived(
    summaryOf({
      changed: changedCount,
      rings: layout.rings,
      tests:
        layout.marks.filter((m) => m.kind === 'test' && m.ring > 0).length +
        layout.aggregates.reduce(
          (sum, a) => (a.sector.startsWith('test:') ? sum + a.count : sum),
          0,
        ),
      aggregated: layout.aggregates.reduce((sum, a) => (a.ring > 0 ? sum + a.count : sum), 0),
      unplotted: layout.unplotted.length,
    }),
  );

  const TINTS = ['ring-1', 'ring-2', 'ring-3', 'ring-4'] as const;
  /** An aggregated change: one filled mark at the largest node size (D01: 8, 10 or 12). */
  const CHANGE_MARK = 12;
  const tint = (ring: number) => TINTS[ring - 1] ?? 'ring-4';
  /** "1 hop 29", "2 hops 0", "8+ hops 6": zero stays visible (DESIGN.md). */
  const ringText = (band: RingBand) =>
    `${band.label} ${band.label === '1' ? 'hop' : 'hops'} ${band.count}`;
  const barStroke = (a: Aggregate) =>
    a.weakest === null || a.weakest === 'not-analysed' ? null : lineStroke(a.weakest, 'edge');
  const aggregateLabel = (a: Aggregate) => aggregateName(a, ringLabelOf.get(a.ring) ?? '');

  // Roving focus: `active` is the stop that holds tabindex 0.
  let active = $state<string | null>(null);
  let focusShown = $state(false);
  let pinnedRing = $state<number | null>(null);
  /** A buried ring label Escape put back (WCAG 1.4.13), until the pointer or focus leaves. */
  let dismissed = $state<string | null>(null);
  /** A pointer pinned the ring: its band comes forward by a cross-fade; a key pins it at once. */
  let ringMotion = $state(false);
  const tabStop = $derived(
    active !== null && stops.some((s) => s.id === active)
      ? active
      : ((stops.find((s) => s.ring === 0) ?? stops[0])?.id ?? null),
  );
  const focusedRing = $derived(
    focusShown && tabStop?.startsWith('r:') ? Number(tabStop.slice(2)) : null,
  );
  const emphasis = $derived(pinnedRing ?? focusedRing);
  /** The change's own words: its caption and its files' names, which a course label avoids. */
  const captionBox = $derived([
    ...(anchors.caption
      ? [
          {
            left: anchors.caption.box.x,
            top: anchors.caption.box.y,
            right: anchors.caption.box.x + anchors.caption.box.width,
            bottom: anchors.caption.box.y + anchors.caption.box.height,
          },
        ]
      : []),
    ...layout.marks.flatMap((m) => (m.changed && m.label ? [m.label.box] : [])),
  ]);
  /** The course line; its labels keep off the change's caption and off every leg (G7). */
  const legs = $derived(courseOf(course.length ? course : retract, captionBox, layout.size));
  const onPath = $derived(onCourse(course));
  /** A selection's path or the emphasised ring: named afresh, so every module of it that has
   *  room is named, not only those the calm view named (E02, E03). */
  const focus = $derived(
    onPath.size > 0
      ? onPath
      : emphasis !== null
        ? new Set(layout.marks.filter((m) => m.ring === emphasis).map((m) => m.path))
        : null,
  );
  const shown = $derived(
    focus
      ? placeLabels(
          layout.marks,
          layout.aggregates,
          layout,
          focus,
          // The path's names may cross its legs, on their halo, as E02's do; never the course's
          // words or the caption.
          (box) => [...captionBox, ...courseBoxes(legs)].some((o) => overlaps(o, box)),
        )
      : layout.marks,
  );
  /** Module labels a drawn course line would overprint: hidden while it is drawn. */
  const yielded = $derived(focus ? new Set<string>() : yielding(shown, legs));
  const needle = $derived(query.trim().toLowerCase());
  const missed = (path: string) => needle !== '' && !path.toLowerCase().includes(needle);
  /** Off the selected path, off the emphasised ring or outside the search: drawn at 3:1,
   *  still selectable. */
  const faded = (path: string, ring: number) =>
    (onPath.size > 0 && !onPath.has(path)) ||
    (emphasis !== null && ring !== emphasis) ||
    missed(path);
  const fadedGroup = (a: Aggregate) =>
    (onPath.size > 0 && !a.members.some((m) => onPath.has(m))) ||
    (emphasis !== null && a.ring !== emphasis) ||
    (needle !== '' && a.members.every(missed));

  /** Items grouped by ring in hop order, so each ring is one target for the sounding. */
  function byRing<T extends { ring: number }>(items: readonly T[]) {
    const rings = [...new Set(items.map((item) => item.ring))].sort((a, b) => a - b);
    return rings.map((ring) => ({ ring, list: items.filter((item) => item.ring === ring) }));
  }
  const marksByRing = $derived(byRing(shown));
  const aggregatesByRing = $derived(byRing(layout.aggregates));
  /** Sector labels count modules on every ring, so they appear with the last ring. */
  const lastRing = $derived(soundingOrder(layout).at(-1) ?? 0);

  /** Runs once when the sheet mounts: untracked, so a new layout never replays it. */
  const sounding: Attachment<SVGSVGElement> = (root) =>
    untrack(() => {
      if (!sound) return;
      const sequencer = createSequencer(() => soundingSteps(root, soundingOrder(layout)), {
        oncomplete: () => {
          stop();
          onsounded?.();
        },
      });
      const skip = () => sequencer.skip();
      let ended = false;
      function stop() {
        if (ended) return;
        ended = true;
        window.removeEventListener('pointerdown', skip, true);
        window.removeEventListener('keydown', skip, true);
        window.removeEventListener('wheel', skip, true);
        // Cancelling leaves nothing behind: the plot is exactly the one drawn without the sounding.
        sequencer.destroy();
      }
      window.addEventListener('pointerdown', skip, true);
      window.addEventListener('keydown', skip, true);
      window.addEventListener('wheel', skip, { capture: true, passive: true });
      void sequencer.play();
      return stop;
    });

  /** Pointer or key: the plot tells the explorer how each selection was made. */
  const watching: Attachment<SVGSVGElement> = () => watchIntent();

  // Each stop's element; `registered` counts changes so the tooltip's anchor follows a stop
  // whose element is drawn afresh (a plain Map, not SvelteMap: its runtime is not shipped).
  // eslint-disable-next-line svelte/prefer-svelte-reactivity -- reactive through `registered`
  const elements = new Map<string, SVGGElement>();
  let registered = $state(0);
  const register =
    (stop: string): Attachment<SVGGElement> =>
    (node) => {
      // untrack: the attachment must not depend on the counter it bumps.
      const bump = () => untrack(() => (registered += 1));
      elements.set(stop, node);
      bump();
      return () => {
        if (elements.get(stop) === node) elements.delete(stop);
        bump();
      };
    };

  // One tooltip: hovered after a rest (instant for a neighbour), or keyboard-focused at once.
  let hovered = $state<string | null>(null);
  let instant = $state(false);
  let timer: ReturnType<typeof setTimeout> | undefined;
  let lastShown = Number.NEGATIVE_INFINITY;
  const tipFor = $derived(hovered ?? (focusShown ? tabStop : null));
  const tipAnchor = $derived(registered >= 0 && tipFor ? (elements.get(tipFor) ?? null) : null);
  const markById = $derived(new Map(layout.marks.map((m) => [markId(m.path), m])));
  const raised = $derived(
    [...new Set([selected, focusShown ? tabStop : null])].flatMap((stop) => {
      const mark = stop ? markById.get(stop) : undefined;
      return mark ? [mark] : [];
    }),
  );
  const aggregateById = $derived(new Map(layout.aggregates.map((a) => [aggregateId(a), a])));

  function tipLines(stop: string | null): string[] {
    if (!stop) return [];
    const mark = markById.get(stop);
    if (mark) return [mark.path, detailOf(mark)];
    const aggregate = aggregateById.get(stop);
    if (aggregate) return [aggregateLabel(aggregate)];
    const band = layout.rings.find((r) => ringId(r.ring) === stop);
    return band ? [ringName(band)] : [];
  }

  function detailOf(mark: Mark): string {
    if (mark.changed)
      return mark.status === 'not-analysed'
        ? 'Changed in this pull request · not parsed'
        : 'Changed in this pull request';
    const hops = mark.hops === 1 ? '1 hop' : `${mark.hops} hops`;
    const basis = mark.basis === 'not-analysed' ? 'not analysed' : mark.basis;
    return `${hops} · ${basis}`;
  }

  function hover(stop: string) {
    clearTimeout(timer);
    const delay = cssPx('--duration-tooltip-delay', 400);
    if (performance.now() - lastShown < delay) {
      instant = true;
      hovered = stop;
      return;
    }
    timer = setTimeout(() => {
      instant = false;
      hovered = stop;
    }, delay);
  }

  function unhover() {
    clearTimeout(timer);
    if (hovered !== null) lastShown = performance.now();
    hovered = dismissed = null;
  }

  function activate(stop: string, how: 'pointer' | 'key') {
    if (stop.startsWith('r:')) {
      const ring = Number(stop.slice(2));
      setRingMotion(how === 'pointer');
      pinnedRing = pinnedRing === ring ? null : ring;
      onring?.(pinnedRing);
      return;
    }
    void follow(stop);
    selected = stop;
    onselect?.(stop, how);
  }

  /** A sector that opens or closes draws the focused stop afresh, as marks or as a group: focus
   *  goes to the first stop that holds one of its modules, never to the page (WCAG 2.4.3). */
  async function follow(stop: string) {
    const held = new Set(aggregateById.get(stop)?.members ?? [stop.slice(2)]);
    await tick();
    if (elements.has(stop)) return;
    const next = stops.find(
      (s) => held.has(s.id.slice(2)) || aggregateById.get(s.id)?.members.some((m) => held.has(m)),
    );
    if (!next) return;
    active = next.id;
    elements.get(next.id)?.focus();
  }

  // A pointer's cross-fade lasts one ring-focus; after it the flag is off, so a search or a key
  // that changes the marks later changes them at once (C12.7). Each new pin restarts the wait.
  let ringTimer: ReturnType<typeof setTimeout> | undefined;
  function setRingMotion(on: boolean) {
    clearTimeout(ringTimer);
    ringMotion = on;
    if (on) ringTimer = setTimeout(() => (ringMotion = false), duration('ring-focus'));
  }
  onDestroy(() => {
    clearTimeout(ringTimer);
    // A plot that goes (the list view, a new report) takes its pinned ring with it.
    if (pinnedRing !== null) onring?.(null);
  });

  function onkeydown(event: KeyboardEvent) {
    if (!tabStop) return;
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      activate(tabStop, 'key');
      return;
    }
    if (event.key === 'Escape') {
      if (selected === null && pinnedRing === null) {
        dismissed = tabStop;
        return;
      }
      event.preventDefault();
      event.stopPropagation();
      void follow(tabStop);
      selected = null;
      if (pinnedRing !== null) onring?.(null);
      pinnedRing = null;
      setRingMotion(false); // Escape never animates
      onselect?.(null, 'key');
      return;
    }
    const next = move(stops, tabStop, event.key);
    if (next === null) return;
    event.preventDefault();
    active = next;
    elements.get(next)?.focus();
  }

  function onfocus(stop: string, event: FocusEvent) {
    active = stop;
    focusShown =
      event.currentTarget instanceof Element && event.currentTarget.matches(':focus-visible');
    if (focusShown) setRingMotion(false); // keyboard focus emphasises a ring at once
  }

  function onclick(stop: string, event: MouseEvent) {
    active = stop;
    focusShown = false;
    activate(stop, byPointer(event.currentTarget) ? 'pointer' : 'key');
  }
</script>

<svelte:window onkeydown={(e) => e.key === 'Escape' && hovered && (dismissed = hovered)} />

<div class="plot-frame">
  <svg
    {@attach sounding}
    {@attach watching}
    class="plot"
    viewBox="0 0 {layout.size} {layout.size}"
    role="group"
    aria-labelledby="{id}-title"
    aria-describedby="{id}-desc"
    data-size={layout.size}
    data-emphasis={emphasis ?? undefined}
    data-course-motion={courseMotion || undefined}
    data-ring-motion={ringMotion || undefined}
    data-focus={focus && ''}
  >
    <title id="{id}-title">Plot of the change: rings are hops from the changed files</title>
    <desc id="{id}-desc">{summary}</desc>
    <defs>
      <HatchPattern id="{id}-place" kind="place" />
      <!-- The caption's ground patch never leaves the disc (a phone's disc is narrower). -->
      <clipPath id="{id}-disc">
        <circle cx={layout.centre} cy={layout.centre} r={layout.r0} />
      </clipPath>
    </defs>

    <g class="bands" aria-hidden="true">
      {#each anchors.bands as band (band.ring)}
        <circle
          data-sound={band.ring}
          class={['band', tint(band.ring), { on: emphasis === band.ring }]}
          cx={layout.centre}
          cy={layout.centre}
          r={band.r}
          stroke-width={band.width}
        />
      {/each}
      <circle data-sound="0" class="disc" cx={layout.centre} cy={layout.centre} r={layout.r0} />
      {#each layout.rings as band (band.ring)}
        <circle
          data-sound={band.ring}
          class={['rule', { on: emphasis === band.ring }]}
          cx={layout.centre}
          cy={layout.centre}
          r={band.outer}
        />
      {/each}
      {#if layout.rings.length}
        <circle data-sound="0" class="rule" cx={layout.centre} cy={layout.centre} r={layout.r0} />
      {/if}
      <!-- Sector bounds cross every ring, so they appear with the last ring and its labels. -->
      <g data-sound={lastRing}>
        {#each anchors.ticks as tick, i (i)}
          <line
            class={['tick', { open: tick.open }]}
            x1={tick.x1}
            y1={tick.y1}
            x2={tick.x2}
            y2={tick.y2}
          />
        {/each}
      </g>
    </g>

    <g class="sectors" data-sound={lastRing}>
      {#each anchors.sectorLabels as label (label.key)}
        <text
          class={['sector-label', { open: label.open }]}
          x={label.x}
          y={label.y}
          text-anchor={label.anchor}
        >
          <!-- E01: the name in the secondary ink, its count in ink and semibold. -->
          <tspan>
            {visible(label.name)} <tspan class="sector-count">{label.count}</tspan>{label.open
              ? ' (open)'
              : ''}
          </tspan>
          {#if label.changed > 0}
            <tspan class="changed-count" x={label.x} dy="1.33em">{label.changed} changed</tspan>
          {/if}
        </text>
      {/each}
    </g>

    <g class="aggregates">
      {#each aggregatesByRing as group (group.ring)}
        <g data-sound={group.ring}>
          {#each group.list as aggregate (barKey(aggregate))}
            {@const stop = aggregateId(aggregate)}
            {@const bar = barAt.get(barKey(aggregate))}
            {@const at = focusAt.get(barKey(aggregate))}
            {@const stroke = barStroke(aggregate)}
            <g
              class={['stop', 'aggregate', { dimmed: fadedGroup(aggregate) }]}
              role="button"
              tabindex={stop === tabStop ? 0 : -1}
              aria-label={aggregateLabel(aggregate)}
              aria-pressed={selected === stop}
              data-stop={stop}
              data-count={aggregate.count}
              {@attach register(stop)}
              onfocus={(event) => onfocus(stop, event)}
              onclick={(event) => onclick(stop, event)}
              {onkeydown}
              onblur={() => (focusShown = false)}
              onpointerenter={() => hover(stop)}
              onpointerleave={unhover}
            >
              {#if at}
                {#if selected === stop}
                  <circle class="select-ring" cx={at.x} cy={at.y} />
                {/if}
                <circle class="hit" cx={at.x} cy={at.y} r={anchors.hits.get(barKey(aggregate))} />
              {/if}
              {#if bar}
                <line
                  class={['bar', aggregate.weakest]}
                  x1={bar.x1}
                  y1={bar.y1}
                  x2={bar.x2}
                  y2={bar.y2}
                  stroke={stroke ? undefined : `url(#${id}-place)`}
                  stroke-dasharray={stroke?.dasharray}
                  stroke-linecap={stroke?.linecap}
                />
              {:else if aggregate.ring > 0}
                <!-- A group of one module: its own node, in its basis (CRITIQUE-2 #8). -->
                <NodeGlyph
                  kind={aggregate.sector.startsWith('test:') ? 'test' : 'source'}
                  basis={aggregate.weakest}
                  unparsed={aggregate.weakest === 'not-analysed'}
                  selected={selected === stop}
                  dimmed={fadedGroup(aggregate)}
                  cx={at?.x ?? aggregate.x}
                  cy={at?.y ?? aggregate.y}
                />
              {:else}
                <NodeGlyph
                  kind="source"
                  basis={null}
                  changed
                  size={CHANGE_MARK}
                  selected={selected === stop}
                  cx={aggregate.x}
                  cy={aggregate.y}
                />
              {/if}
              {#if at && stop === tabStop && focusShown}
                <circle class="focus-ring" cx={at.x} cy={at.y} />
              {/if}
            </g>
          {/each}
        </g>
      {/each}
    </g>

    <g class="course-lines" aria-hidden="true">
      {#each legs as leg, i (leg.key)}
        {@const stroke = lineStroke(leg.basis, 'edge')}
        <mask
          id="{id}-leg-{i}"
          maskUnits="userSpaceOnUse"
          x="0"
          y="0"
          width={layout.size}
          height={layout.size}
        >
          <line
            class="reveal"
            data-leg-reveal={leg.to}
            x1={leg.x1}
            y1={leg.y1}
            x2={leg.x2}
            y2={leg.y2}
          />
        </mask>
        <line
          class={['leg', leg.basis]}
          x1={leg.x1}
          y1={leg.y1}
          x2={leg.x2}
          y2={leg.y2}
          stroke-dasharray={stroke.dasharray}
          stroke-linecap={stroke.linecap}
          mask="url(#{id}-leg-{i})"
        />
      {/each}
    </g>

    <g class="marks">
      {#each marksByRing as group (group.ring)}
        <g data-sound={group.ring}>
          {#each group.list as mark (mark.path)}
            {@const stop = markId(mark.path)}
            <g
              class="mark stop"
              role="button"
              tabindex={stop === tabStop ? 0 : -1}
              aria-label={markName(mark)}
              aria-pressed={selected === stop}
              data-path={mark.path}
              data-ring={mark.ring}
              data-stop={stop}
              {@attach register(stop)}
              onfocus={(event) => onfocus(stop, event)}
              onclick={(event) => onclick(stop, event)}
              {onkeydown}
              onblur={() => (focusShown = false)}
              onpointerenter={() => hover(stop)}
              onpointerleave={unhover}
            >
              <circle class="hit" cx={mark.x} cy={mark.y} r={anchors.hits.get(mark.path)} />
              <NodeGlyph
                kind={mark.kind}
                basis={mark.basis}
                changed={mark.changed}
                unparsed={mark.status === 'not-analysed'}
                selected={selected === stop}
                focused={stop === tabStop && focusShown}
                dimmed={faded(mark.path, mark.ring)}
                cx={mark.x}
                cy={mark.y}
              />
            </g>
          {/each}
        </g>
      {/each}
    </g>

    <!-- Names are drawn after every mark: a focus's name may cross a dimmed mark, on its halo
         (E02), and no mark is ever painted over a name (G7 round 11). -->
    <g class="mark-names" aria-hidden="true">
      {#each marksByRing as group (group.ring)}
        <g data-sound={group.ring}>
          {#each group.list as mark (mark.path)}
            {#if mark.label && !yielded.has(mark.path) && ((focus && !mark.changed) || !anchors.shed.has(mark.path))}
              <text
                class={[
                  'mark-label',
                  {
                    test: mark.kind === 'test',
                    changed: mark.changed,
                    faded: faded(mark.path, mark.ring),
                  },
                ]}
                data-name-of={mark.path}
                x={mark.label.x}
                y={mark.label.y}
                text-anchor={mark.label.anchor}
              >
                {visible(mark.label.text)}
              </text>
            {/if}
          {/each}
        </g>
      {/each}
    </g>

    <!-- The selected and the keyboard-focused mark are drawn again on top, so a neighbour at the
         12 px pitch never covers their rings (ADR-0053). -->
    <g class="raised" aria-hidden="true">
      {#each raised as mark (mark.path)}
        <NodeGlyph
          kind={mark.kind}
          basis={mark.basis}
          changed={mark.changed}
          unparsed={mark.status === 'not-analysed'}
          selected={selected === markId(mark.path)}
          focused={markId(mark.path) === tabStop && focusShown}
          cx={mark.x}
          cy={mark.y}
        />
      {/each}
    </g>

    <!-- The caption sits over the legs and under the badges: a leg passing under it is knocked
         out by a patch of the disc's own ground, so its count always reads (CRITIQUE-2 #3). -->
    {#if anchors.caption}
      <g data-sound="0" aria-hidden="true">
        <rect
          class="knockout"
          clip-path="url(#{id}-disc)"
          x={anchors.caption.box.x}
          y={anchors.caption.box.y}
          width={anchors.caption.box.width}
          height={anchors.caption.box.height}
        />
        <text class="caption" x={anchors.caption.x} y={anchors.caption.y} text-anchor="middle">
          <tspan class={['caption-count', { large: anchors.caption.large }]}>{changedCount}</tspan>
          <tspan x={anchors.caption.x} dy={anchors.caption.large ? '2em' : '1.33em'}>changed</tspan>
        </text>
      </g>
    {/if}

    {#if anchors.emptyNote}
      <text class="empty-note" x={anchors.emptyNote.x} y={anchors.emptyNote.y} text-anchor="middle">
        No other module imports the changed files.
      </text>
    {/if}

    <g class="course-labels" aria-hidden="true">
      {#each legs as leg (leg.key)}
        <g data-leg-detail={leg.to}>
          {#if leg.label}
            <text class="leg-label" x={leg.label.x} y={leg.label.y} text-anchor={leg.label.anchor}>
              {visible(leg.label.text)}
            </text>
          {/if}
          {#if leg.hop !== null}
            <circle class="hop-badge" cx={leg.badge.x} cy={leg.badge.y} />
            <text class="hop-numeral" x={leg.badge.x} y={leg.badge.y} text-anchor="middle">
              {leg.hop}
            </text>
          {/if}
        </g>
      {/each}
    </g>

    <g class="ring-labels">
      {#each layout.rings as band (band.ring)}
        {@const stop = ringId(band.ring)}
        {@const at = labelAt.get(band.ring)}
        {#if at}
          <!-- A buried label (ADR-0057 F) shows its numeral; hover, focus and emphasis show it
               whole, on its halo, until Escape puts it back; a pin always shows it whole. -->
          {@const whole =
            !at.buried ||
            pinnedRing === band.ring ||
            (dismissed !== stop && (hovered === stop || emphasis === band.ring))}
          {@const box = whole ? at.box : at.short}
          <g
            data-sound={band.ring}
            class={['stop', 'ring-stop', { on: emphasis === band.ring }]}
            role="button"
            tabindex={stop === tabStop ? 0 : -1}
            aria-label={ringName(band)}
            aria-pressed={pinnedRing === band.ring}
            data-stop={stop}
            {@attach register(stop)}
            onfocus={(event) => onfocus(stop, event)}
            onclick={(event) => onclick(stop, event)}
            {onkeydown}
            onblur={() => ((focusShown = false), (dismissed = null))}
            onpointerenter={() => hover(stop)}
            onpointerleave={unhover}
          >
            <rect class="label-box" x={box.x} y={box.y} width={box.width} height={box.height} />
            <text class="ring-label" x={at.x} y={at.y} text-anchor="middle" aria-hidden="true">
              {whole ? ringText(band) : band.label}
            </text>
            {#if stop === tabStop && focusShown}
              <rect class="focus-box" x={box.x} y={box.y} width={box.width} height={box.height} />
            {/if}
          </g>
        {/if}
      {/each}
    </g>

    <g class="place">
      <rect
        aria-hidden="true"
        class="swatch"
        x={anchors.notAnalysed.swatch.x}
        y={anchors.notAnalysed.swatch.y}
        width={anchors.notAnalysed.swatch.width}
        height={anchors.notAnalysed.swatch.height}
        fill="url(#{id}-place)"
      />
      <text
        class="place-label"
        x={anchors.notAnalysed.text.x}
        y={anchors.notAnalysed.text.y}
        text-anchor="end"
      >
        Not analysed {notAnalysed}
      </text>
    </g>

    <g class="neatline" aria-hidden="true">
      <rect
        class="outer"
        x={anchors.frame.outer.x}
        y={anchors.frame.outer.y}
        width={anchors.frame.outer.width}
        height={anchors.frame.outer.height}
      />
      <rect
        class="inner"
        x={anchors.frame.inner.x}
        y={anchors.frame.inner.y}
        width={anchors.frame.inner.width}
        height={anchors.frame.inner.height}
      />
    </g>
  </svg>
  <PlotTooltip anchor={tipAnchor} lines={tipLines(tipFor)} instant={instant || !hovered} />
</div>

<style>
  .plot-frame {
    position: relative;
  }

  .plot {
    display: block;
    inline-size: 100%;
    block-size: auto;
    max-inline-size: 100%;
    background: var(--surface);
    font-family: var(--font-lettering);
    font-size: var(--type-micro-size);
    user-select: none;
  }

  /* Hairlines keep their width at any scale and device pixel ratio. */
  .rule,
  .tick,
  .neatline rect {
    vector-effect: non-scaling-stroke;
    fill: none;
  }

  .band {
    fill: none;
  }

  .ring-1 {
    stroke: var(--ring-1);
  }

  .ring-2 {
    stroke: var(--ring-2);
  }

  .ring-3 {
    stroke: var(--ring-3);
  }

  .ring-4 {
    stroke: var(--ring-4);
  }

  /* A focused ring keeps its tint; the other bands fall back to the ground (E03). Each band is its
     own annulus, so receding is opacity alone (C12.4c). */
  [data-emphasis] .band:not(.on) {
    opacity: 0;
  }

  /* A pointer on a ring label: the bands cross-fade, in at ring-focus, back at ring-release, and
     the marks' dimming cross-fades with them. A key changes it at once. */
  .plot[data-ring-motion] .band {
    transition: opacity var(--duration-ring-release) var(--ease-out);
  }

  .plot[data-ring-motion][data-emphasis] .band:not(.on) {
    transition-duration: var(--duration-ring-focus);
  }

  .plot[data-ring-motion] :global(.core),
  .plot[data-ring-motion] .bar {
    transition: stroke var(--duration-ring-focus) var(--easing-hover);
  }

  .disc,
  .knockout {
    fill: var(--surface);
  }

  .rule {
    stroke: var(--mark-dimmed);
    stroke-width: var(--ring-rule-width);
  }

  .rule.on {
    stroke: var(--mark);
    stroke-width: var(--ring-rule-focused);
  }

  .tick {
    stroke: var(--text-secondary);
    stroke-width: var(--border-hairline);
  }

  /* An opened sector's two rules, in ink (E09). */
  .tick.open {
    stroke: var(--mark);
  }

  .neatline .outer {
    stroke: var(--mark);
    stroke-width: var(--neatline-outer-width);
  }

  .neatline .inner {
    stroke: var(--mark);
    stroke-width: var(--border-neatline-inner);
  }

  text {
    fill: var(--text);
    dominant-baseline: middle;
    /* The label halo: a ground-coloured stroke painted under each glyph. */
    paint-order: stroke;
    stroke: var(--surface);
    stroke-width: var(--label-halo);
    stroke-linejoin: round;
  }

  .sector-label {
    fill: var(--text-secondary);
  }

  /* While a selection or a pinned ring is named, the sector labels (counts) give way to its
     names, which may land on them (G7: "reporting 10" under reporting/graph.py); an opened
     sector keeps its name (E09). */
  .plot[data-focus] .sector-label:not(.open) {
    opacity: 0;
  }

  .sector-count {
    fill: var(--text);
    font-weight: var(--weight-semibold);
  }

  /* The opened sector is named in ink, as E09's "pkg7 (open)". */
  .sector-label.open {
    fill: var(--text);
    font-weight: var(--weight-semibold);
  }

  .changed-count,
  .caption,
  .mark-label.changed {
    fill: var(--pull-request);
  }

  .mark-label {
    font-family: var(--font-data);
    /* The mark is the target (its hit circle); its name never takes a neighbour's pointer. */
    pointer-events: none;
  }

  .mark-label.test {
    font-style: italic;
  }

  .ring-label,
  .caption-count {
    font-family: var(--font-soundings);
    font-weight: var(--weight-soundings);
    font-variant-numeric: var(--numeric-soundings);
  }

  .caption-count.large {
    font-size: var(--type-centre-count-size);
  }

  [data-emphasis] .ring-stop:not(.on) .ring-label {
    fill: var(--text-secondary);
  }

  /* A faded mark gives up its name: a selection names its path (E02), a pinned ring its own
     modules (E03), a search its matches. The mark stays, dimmed and selectable. */
  .mark-label.faded {
    opacity: 0;
  }

  .plot[data-ring-motion] .mark-label {
    transition: opacity var(--duration-ring-focus) var(--easing-hover);
  }

  .plot[data-course-motion] .mark-label {
    transition: opacity var(--duration-course-dim) var(--easing-hover);
  }

  .place-label,
  /* E10b: the sentence at body size, medium, in ink. */
  .empty-note {
    font-size: var(--type-body-size);
    font-weight: var(--weight-medium);
    fill: var(--text);
  }

  .swatch {
    stroke: var(--basis-not-analysed-stroke);
    stroke-width: var(--border-hairline);
  }

  .bar {
    stroke: var(--mark);
    stroke-width: var(--aggregate-bar-width);
  }

  .leg {
    stroke: var(--mark);
    stroke-width: var(--basis-confirmed-width);
    fill: none;
  }

  .leg.conditional {
    stroke-width: var(--basis-conditional-width);
  }

  /* The leg's mask: a solid copy, wide enough to cover the leg and its caps. White shows. */
  .reveal {
    fill: none;
    stroke: white;
    stroke-width: var(--hop-badge-size);
  }

  /* Storyboard 2: while the course line moves, unrelated marks dim by a colour cross-fade. */
  .plot[data-course-motion] :global(.core),
  .plot[data-course-motion] .bar {
    transition: stroke var(--duration-course-dim) var(--easing-hover);
  }

  .hop-badge {
    r: calc(var(--hop-badge-size) / 2);
    fill: var(--surface);
    stroke: var(--mark);
    stroke-width: var(--hop-badge-ring);
  }

  .hop-numeral {
    font-family: var(--font-soundings);
    font-weight: var(--weight-soundings);
    font-variant-numeric: var(--numeric-soundings);
    stroke: none;
  }

  .leg-label {
    font-family: var(--font-data);
  }

  .aggregate.dimmed .bar {
    stroke: var(--mark-dimmed);
  }

  /* Stops: the drawn focus ring replaces the browser outline; hover only on fine pointers. */
  .stop {
    cursor: pointer;
    outline: none;
  }

  /* Each hit circle's radius comes from anchors.ts (a CSS r would override it): at most half
     the 24 px target, never overlapping a neighbour's (ADR-0053). */
  .hit {
    fill: transparent;
  }

  /* Touch: a finger needs 44 px, which the plot's pitch cannot give, so on a coarse pointer the
     plot only shows and the list is the control (handoff Gaps, "Phone plot touch targets"). */
  @media (pointer: coarse) {
    .stop {
      pointer-events: none;
    }
  }

  .raised {
    pointer-events: none;
  }

  .label-box {
    fill: transparent;
  }

  /* A pinned ring's label is boxed in ink (E03); the focus box stays the focus colour. */
  .ring-stop.on[aria-pressed='true'] .label-box {
    stroke: var(--mark);
    stroke-width: var(--border-strong);
    rx: var(--radius-control);
  }

  .focus-ring {
    r: var(--node-focus-r);
    fill: none;
    stroke: var(--focus);
    stroke-width: var(--focus-width);
  }

  .select-ring {
    r: var(--node-select-r);
    fill: var(--surface);
    stroke: var(--mark);
    stroke-width: var(--node-select-width);
  }

  .focus-box {
    fill: none;
    stroke: var(--focus);
    stroke-width: var(--focus-width);
  }

  @media (hover: hover) and (pointer: fine) {
    .mark:hover :global(.core) {
      stroke-width: var(--node-hover-outline);
    }

    .ring-stop:hover .ring-label {
      text-decoration: underline;
    }

    .aggregate:hover .bar {
      stroke: var(--text);
    }
  }

  @media (forced-colors: active) {
    .disc,
    .knockout {
      fill: Canvas;
    }

    .band {
      stroke: Canvas;
    }

    .changed-count,
    .caption,
    .mark-label.changed {
      fill: CanvasText;
    }

    .focus-ring,
    .focus-box {
      stroke: Highlight;
    }
  }
</style>
