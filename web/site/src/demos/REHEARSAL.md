# Rehearsal: the review demo (C12.6a)

Stageshow's hand-over note (its `references/verify.md`) for `review/ReviewDemo.tsx`, filmed into `web/site/public/demos/` by `film-review.mjs` (ADR-0050).

## The gold it started from

`hero-demo`: the closest gold for an animated hero with a cursor gesture and a second window coming forward. Kept from it:

- the stage size (720 × 420);
- corner bleed;
- the receded window behind the one that comes forward;
- a 5-beat script with a hold before the reset;
- a compact design below 600 px.

## What changed

- **Look:** every `--ss-*` token is mapped to the site's semantic tokens in `review/look.css`. The type is the site's own IBM Plex subset, controls are ink, and magenta marks only the change.
- **Content:** a made-up pull request on a neutral code host (no real host's mark), PRScope's comment in the renderer's words, and an explorer sheet drawn to the mark grammar (solid confirmed, dashed conditional).
- **Story:**
  1. a commit lands;
  2. the comment arrives;
  3. the reviewer opens `explorer.html` from the comment;
  4. selects a module;
  5. its course line draws leg by leg, with badges and labels and a one-line "why".

  After a 2 s hold, the reviewer closes the explorer (the seen cause), and the comment and commit leave newest first.

- **Honesty:** the real comment lists "Directly affected" under a heading, not in a collapsible section. So the demo shows the list as rendered and opens the explorer from the comment's explorer line, rather than drawing UI the product does not have.
- **Compact (358 × 356):** a second design, not a squeeze. The pull request shows only as tall as it is wide (`framing:` gate). The comment keeps its verdict and explorer line and leaves the table and list out. The plot is 220 px with type that renders at 10 px or more.

## Filmed

- `film.mjs --gate` passed on:
  - the wide loop (Day, 720);
  - the wide loop (Night, `--dark`);
  - the compact loop (Day, 390).
- Stills under `--reduced` at 720 and 390, both themes.
- Remaining manual line, judged and kept: "same-box content change" on the plot at the selection (the dimming cross-fade and the legs drawing in their masks).
- `film-review.mjs`: 4 loops of 12.8 to 13.2 s at 30 fps, seamless from the script's `start` mark to its next.
- On the page (`dev.py shots`, review-film checks):
  - the still alone under reduced motion, with no film requested;
  - plays on screen and pauses off screen and in a hidden tab;
  - the compact film at 390 and Night's film in the dark scheme.

## Not checked

- Safari and Firefox playback of VP9 WebM. The still stays where `canPlayType` says no; actual playback was not observed there.
- A touch device.
- The opening frame is the pull request before its commit: a quiet still for 0.7 s, by design, so the first beat has something to land on.
