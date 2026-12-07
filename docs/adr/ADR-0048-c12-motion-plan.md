# ADR-0048 C12 motion plan: a fixed-length sounding, pointer-only motion, no GSAP in the explorer

Status: accepted (its home-narrative line superseded by ADR-0051) · Date: 2026-12-06 · Chunk: C12.1 · Supersedes ADR-0036's first-paint decision

## Context
C12 asks for two signature moments (the sounding and the course line), a score that assembles, micro-interactions, a scroll-driven home page, two Stageshow demos, and GSAP core, ScrollTrigger and Flip where the budget allows. Four facts constrain it:
- ADR-0036 retired the 1,300 ms sounding as costume and fake progress.
- Storyboards 2 and 4 animate on Enter, but the brief says nothing animates on keyboard actions.
- ADR-0013 and ADR-0040 keep GSAP's licence out of the MIT wheel through gates.
- Budgets come from ADR-0045 and `check-site`; HC3 and HC6 apply.

The rows are in docs/design/MOTION_PLAN.md.

## Options and tradeoffs
- **First paint.**
  - (a) ADR-0036's 200 ms fade.
  - (b) A ring-by-ring sounding, fixed length, skippable, played once.
  - (c) No motion. This is what ships today: the token is unused (checked by grep).
  - (b) delivers the brief's signature moment. It reverses ADR-0036 and takes on its risk; it can be removed later as one component.
- **Keyboard.** (a) Pointer only; (b) Enter animates like a click (CD1.3); (c) Enter animates unless the key repeats. Option (a) loses keyboard users nothing, because every end state is drawn without motion.
- **GSAP in the explorer.** Checked on 2026-12-06 with Vite 8.3.8 and gsap 3.15.1:
  - core with a timeline: 91,674 B min / 29,894 B gzip;
  - Flip: +30,908 / +9,267 B;
  - ScrollTrigger: +56,303 / +18,700 B.

  The explorer's JS is 192,606 of 222,000 B, so core alone is 28 % over. It would also reverse the licence gates.
- **Home narrative.** The page is 23,949 of 60,000 B gzip (checked with `build:site`).
  - (a) The GSAP engine started by an IntersectionObserver: about 54 KB.
  - (b) ScrollTrigger: about 72.5 KB, over budget.
  - (c) The Web Animations engine: no GSAP shipped.
  - (d) No narrative.

## Decision
- **Sounding, option (b).** Each ring's marks, rule, label and count fade in together, in hop order, over 480 ms for every report. It plays once, and any input skips it. This supersedes ADR-0036's first paint and the handoff's "Sounding retired" note.
- **Pointer only, option (a).** Motion needs a `pointerdown` on the same target before the `click`. This amends storyboards 2 and 4.
- **No GSAP in the explorer.**
- **Home narrative, option (a).** ScrollTrigger and Flip load nowhere.
- **Cut:** the tab underline and panel crossfade, the sort FLIP, the filter fades and the count swap.
- **Score:** the total shows from frame 0.

## Because
1. **Licence:** every gate holds.
2. **Honest results:**
   - counts appear with their marks;
   - a fixed duration cannot read as a longer search;
   - no number is held back;
   - every end state is drawn without motion.
3. **Simplicity:** one engine in the explorer and one trigger rule.
4. **Speed:** every page stays within its measured budget.

## Second opinion
Agree with changes.

Adopted:
- counts fade in with their ring;
- the fixed duration;
- formal supersession of ADR-0036;
- the total shown from frame 0;
- `pointerdown` detection, tested with a synthetic click;
- a step reached by a jump or a restored scroll is drawn at its end state;
- the narrative reads layout data, not the sounding's code;
- view transitions only where supported, and never in the demo embed;
- a verify column;
- the C10 shots follow-up moves to C12.2;
- the over-budget cut order: narrative first, then Stageshow.

Rejected:
- Cutting the sounding: the brief asks for it, and the fixes remove both of ADR-0036's objections.
- Cutting Stageshow: the brief asks for it. Its content will be real reports of generated fixtures (honest-impact 12), and ADR-0049 records weight, licence and age first.
- The Web Animations engine on the home page: the brief names GSAP, it fits the budget, and swapping engines is one import.

## Consequences
- C12.2 adds the `sounding` tokens, the frame harness and the missing shots.
- The handoff's first-paint and Enter rows are read through this ADR.
- ADR-0036's other decisions stand.

## Revisit when
- The sounding is found slow, or a trace shows a frame over 50 ms.
- The home page nears its budget; then move it to the Web Animations engine.
- GSAP's licence changes.
