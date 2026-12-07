<!-- The loading arc (C01 "loading"): decorative; the control carries aria-busy. -->
<svg class="spinner" viewBox="0 0 12 12" aria-hidden="true" focusable="false">
  <circle class="track" cx="6" cy="6" r="4.5" />
  <path class="arc" d="M6 1.5 A4.5 4.5 0 0 1 10.5 6" />
</svg>

<style>
  .spinner {
    flex: none;
    inline-size: var(--spinner-size);
    block-size: var(--spinner-size);
    fill: none;
    stroke: currentColor;
    stroke-width: var(--spinner-stroke);
    animation: turn var(--duration-spinner) linear infinite;
  }

  .track {
    opacity: 0.3;
  }

  .arc {
    stroke-linecap: round;
  }

  @keyframes turn {
    to {
      rotate: 1turn;
    }
  }

  /* Gentler, not gone: a still arc reads as a frozen icon, and aria-busy speaks only to screen
     readers, so the arc keeps turning at a slower pace (C12.7 review). */
  @media (prefers-reduced-motion: reduce) {
    .spinner {
      animation-duration: calc(var(--duration-spinner) * 2.5);
    }
  }
</style>
