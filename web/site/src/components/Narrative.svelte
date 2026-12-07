<script lang="ts">
  // The home page's narrative island (C12.5, ADR-0051): client:visible, so nothing loads until
  // the steps near the viewport. It renders only an empty track beside the three steps; GSAP
  // and the narrative load only when the effect can run (SCRUB_MEDIA, then canScrub), and are
  // killed and removed when the island goes. The steps and their static plots are Astro's.
  import type { Attachment } from 'svelte/attachments';
  import { SCRUB_MEDIA } from '../motion/scrub-media';

  const narrative: Attachment<HTMLElement> = (track) => {
    const root = track.closest<HTMLElement>('.narrative');
    const media = window.matchMedia(SCRUB_MEDIA);
    let stop: (() => void) | undefined;
    let gone = false;
    const start = async () => {
      if (stop || !root || !media.matches) return;
      const { canScrub, startNarrative } = await import('../motion/narrative');
      if (gone || stop || !canScrub(window)) return;
      stop = startNarrative(root, track);
    };
    media.addEventListener('change', start);
    void start();
    return () => {
      gone = true;
      media.removeEventListener('change', start);
      stop?.();
    };
  };
</script>

<div class="track" aria-hidden="true" inert {@attach narrative}>
  <div class="stage"></div>
</div>

<style>
  /* Spans the steps for client:visible's observer; it takes no space and shows nothing until
     the narrative places it over the plots' column (inline styles, narrative.ts). */
  .track {
    position: absolute;
    inset: 0;
    visibility: hidden;
    pointer-events: none;
  }

  :global(.narrative.scrubbing) .track {
    visibility: visible;
  }

  /* Sticks at the viewport's centre (top set by narrative.ts). A container like the figure's,
     so the copied drawings pick the size the figures show. */
  .stage {
    position: sticky;
    display: grid;
    container-type: inline-size;
    inline-size: 100%;
  }

  .stage > :global(.layer) {
    grid-area: 1 / 1;
  }

  /* The course layer lies over the rings layer, whose sheet is the same ground, so its own sheet
     is clear: what it has not shown yet must not cover the rings. */
  .stage > :global(.course svg.plot) {
    background: none;
  }

  @media print {
    .track {
      display: none;
    }
  }
</style>
