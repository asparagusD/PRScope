<script lang="ts">
  // A pinned ring (handoff E03): the ring's modules by path, each with its import path back to
  // the change, as the report gives it (`why`). Escape, or the ring label again, unpins it.
  import PathLabel from '$web/ui/marks/PathLabel.svelte';
  import { visible } from '$web/ui/text';
  import type { RingPanel } from './states';

  interface Props {
    panel: RingPanel;
  }

  let { panel }: Props = $props();
</script>

<section class="ring" aria-labelledby="ring-title">
  <h2 id="ring-title" class="title">
    {panel.title}
    <span class="count">{panel.modules.length}</span>
  </h2>
  <p class="sentence">{panel.sentence}</p>
  <ul>
    {#each panel.modules as m (m.path)}
      <li>
        <PathLabel path={m.path} test={m.test} fit strong />
        {#if m.via.length > 0}
          <p class="via">
            {#each m.via as step, i (i)}{m.via.length === 1
                ? 'imports '
                : i === 0
                  ? 'via '
                  : i === m.via.length - 1
                    ? ' to '
                    : ' via '}<bdi>{visible(step)}</bdi>{/each}
          </p>
        {/if}
      </li>
    {/each}
  </ul>
</section>

<style>
  .ring {
    display: grid;
    gap: var(--space-8);
    min-inline-size: 0;
    padding-block-start: var(--space-12);
    border-block-start: var(--border-ink) solid var(--border-strong-color);
  }

  .title {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: var(--space-8);
    margin: 0;
    font-family: var(--font-lettering);
    font-size: var(--type-body-size);
    line-height: var(--type-body-line);
    font-weight: var(--weight-semibold);
  }

  .count {
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
    font-weight: var(--weight-regular);
    color: var(--text-secondary);
  }

  .sentence {
    margin: 0;
    font-size: var(--type-small-size);
    line-height: var(--type-small-line);
    color: var(--text-body);
  }

  ul {
    margin: 0;
    padding: 0;
    list-style: none;
  }

  li {
    display: grid;
    gap: var(--space-2);
    padding-block: var(--space-8);
    border-block-end: var(--border-hairline) solid var(--rule);
    min-inline-size: 0;
  }

  .via {
    margin: 0;
    font-family: var(--font-data);
    font-size: var(--type-micro-size);
    line-height: var(--type-micro-line);
    color: var(--text-secondary);
    overflow-wrap: anywhere;
  }
</style>
