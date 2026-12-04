# web/src/motion

The motion language shared by the explorer and the site (docs/design/MOTION.md, ADR-0040).

- `tokens.ts`: the duration and easing tokens as values, read from the custom properties in `styles/tokens.css`.
- `reduced.ts`: the reduced-motion preference as a reactive value.
- `transitions.ts`: Svelte `in:` / `out:` functions on the tokens (`fade`, `rise`, `grow`, `drawStroke`).
- `sequencer.ts`: ordered steps across elements, skippable, reversible, interruptible, with completion and clean-up; the Web Animations engine the explorer uses.
- `number.ts`: stepping a number between two real values, exact at the ends (geometry only, never text).
- `contract.ts`: the sequencer contract every engine must pass (Vitest for GSAP, the lab in a browser for Web Animations).

GSAP may be imported only under `web/site/` (ADR-0013); the site's engine is `web/site/src/motion/gsap-engine.ts`. Only transform, opacity and stroke-dashoffset move.
