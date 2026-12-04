# Design and motion skill notes

Reference for later chunks: what each installed skill is called, how to type it, what it runs, and where it came from. Everything here was read from the installed copies on 2026-12-03. The frontend is Svelte and Astro (D13). From skills whose examples are React we take rules and values, never code.

## Sources (pin these to repeat the install)

Installed with `npx skills@1.10.0 add <source> --skill <name> -a claude-code --copy -y`, with `DO_NOT_TRACK=1` so the CLI sends no telemetry. `skills-lock.json` at the repository root records the source, commit and content hash of every skill except Impeccable, and `npx skills install` restores them.

| Source | Commit or version | Licence | Skills installed |
|---|---|---|---|
| pbakaus/impeccable (npm `impeccable`) | npm 4.13.1 (published 2026-12-02); skill `version: 4.13.1`; engine 0.1.35 | Apache-2.0 | impeccable, plus 5 subagents in `.claude/agents/impeccable-*.md` |
| Leonxlnx/taste-skill | 952435f63acece7d2fcb4b4d3c1786c1c43603e0 (tasteskill 2.5.1) | MIT | design-taste-frontend |
| benjitaylor/skills | 299140fafd08df55a9c234e610c3f64af3f45531 (stageshow `version: 1.1.1`) | MIT folder licence, with exceptions in `stageshow/NOTICE.md` | stageshow |
| emilkowalski/skills | f2a50de0df80919bea4a498af1c7d2b38bce5ebf | MIT | emil-design-eng, animate, review-animations, improve-animations, find-animation-opportunities, animation-vocabulary, animation-performance, break-ui |
| anthropics/skills | 6e83444ffacecd38b93d1be8381967de84a427f6 | Apache-2.0 (per-skill LICENSE.txt) | frontend-design, webapp-testing |
| greensock/gsap-skills | aed9cfd3277740755f6bfc1155c7aa645403b760 | MIT | gsap-core, gsap-timeline, gsap-scrolltrigger, gsap-plugins, gsap-performance, gsap-frameworks |
| sveltejs/ai-tools | 5c3ad9bac30f332e3e539d0a36a2c7822c44def2 | MIT | svelte-core-bestpractices |

Impeccable was installed with `npx impeccable install --providers=claude --scope=project`. To repeat it exactly: `npx impeccable@4.13.1 install --providers=claude --scope=project`. The installer also:

- downloads a native engine to `~/.impeccable/bin/0.1.35/impeccable.exe`. Its SHA-256 `e1c43dcb3affab0c6a06e37ecdba4a81f10f05b904ae918164636542901e1bd8` matches `impeccable/scripts/engine-checksums.txt` (checked);
- writes three hooks into `.claude/settings.local.json`. We moved them, unused, to `.claude/hooks-disabled/impeccable.hooks.json`. C9.1 kept them off (ADR-0038); the detector runs by hand in design-review.

Not committed (third-party terms, kept local, restored by `npx skills install`): `design-taste-frontend/assets/`, `stageshow/assets/app-icons.ts`, and the Linear, Amex and USDC logos in `stageshow/kit/brands/`. See `.claude/skills/THIRD_PARTY_NOTICES.md`.

## Availability (`.claude/settings.json` → `skillOverrides`)

| Skill | State | Why |
|---|---|---|
| design-taste-frontend | `off` | Its own frontmatter declares a Stop hook (`node scripts/gate.mjs --hook claude`, 600 s timeout, can block stopping). ADR-0038 keeps it off; its rules are read directly, for the landing page only. |
| stageshow | `user-invocable-only` | React kit for marketing illustrations; used only in the isolated island (C12.6), never for the explorer. |
| all others | on | |

Only skills that suit the explorer load automatically. design-taste-frontend stays off (ADR-0038): read its SKILL.md rules for the landing page and apply the surface dials in DESIGN.md.

## Impeccable (4.13.1)

Typed as `/impeccable <command> [target]`. With no argument it opens a menu and runs nothing.

| Group | Commands |
|---|---|
| Set-up | `/impeccable init` (writes PRODUCT.md; alias `teach`), `/impeccable document` (writes DESIGN.md), `/impeccable extract` (consolidate tokens and components), `/impeccable shape` (plan the UX before code), `/impeccable craft` (deprecated alias for normal new work) |
| Evaluate | `/impeccable critique` (UX review with heuristic scores), `/impeccable audit` (accessibility, performance, responsive checks) |
| Refine | `/impeccable polish`, `/impeccable bolder`, `/impeccable quieter`, `/impeccable distill`, `/impeccable harden`, `/impeccable onboard` |
| Enhance | `/impeccable animate`, `/impeccable colorize`, `/impeccable typeset`, `/impeccable layout`, `/impeccable delight`, `/impeccable overdrive` |
| Fix | `/impeccable clarify`, `/impeccable adapt` |
| Optimise | `/impeccable optimize` |
| Iterate | `/impeccable live` (browser variant picker, local helper on port 8400), `/impeccable generate [n] [action] [element]` |
| Admin | `/impeccable pin <cmd>`, `/impeccable unpin <cmd>`, `/impeccable hooks on|off|status|ignore-rule|ignore-file|ignore-value|reset`, `/impeccable doctor`, `/impeccable foundations [id]` |

Detector, from the command line (bash; on Windows `impeccable.cmd`):

```sh
.claude/skills/impeccable/scripts/impeccable detect [--json] [--no-config] [--no-inline-ignores] \
  [--viewport WxH] [--cdp 9222 --target <id>] <files|dirs|URL>
```

- Exit code 0 means no findings, 2 means findings.
- It reads PRODUCT.md, DESIGN.md and `.impeccable/config.json` / `config.local.json` (ignores), and writes its state under `.impeccable/` (git-ignored).
- `impeccable hook` is the verb the parked hooks call: a quick scan after Edit/Write and a deeper pass on Stop. It only prints reminders and never blocks.

Rules for us:

- **Never sign in.** `npx impeccable login` is never run. While signed in, critiques and audits are saved to a remote Impeccable account ("Saved to Impeccable: <url>").
- **Don't use `generate-image`.** It needs an external image API key, which is outside the no-paid-service rule.
- **`foundations` and `font-fetch` touch the network.** `foundations` queries npm and the deployed site once a day; `font-fetch` downloads Google Fonts. Use them deliberately.
- **Silence the update check if wanted.** Set `"stalenessCheck": false` in `.impeccable/config.json`, or `IMPECCABLE_NO_STALENESS_CHECK=1` for one session.
- **Examples are framework-neutral.** HTML, Svelte, Astro, Vue and JSX all appear.
- **Invocation:** `user-invocable: true` with no `disable-model-invocation`, so Claude may load it on its own.

## Taste skill (design-taste-frontend 2.5.1)

- **Dials:** none in 2.5.1. The variance, motion and density dials of earlier releases do not exist in this version; the skill says to deal choices rather than tune them ("Deal, never choose by taste", SKILL.md:196). The knobs it does have:
  - choices dealt by `assets/layout/deal.mjs` and `scripts/start.mjs deal` and tracked in history: palette, type pairing, hero, radius `sharp|soft|round`, button style `solid|pill|tonal|arrow`;
  - `<html data-motion>` in the starter (`data-motion="live"` is mentioned in `gate.md`);
  - gate rounds `--rounds N`, default 3;
  - environment variables `TASTE_SKILL_RECENT`, `TASTE_SKILL_TMP`, `TASTE_SKILL_ICON_CACHE` and `CHROME_PATH`.
- **Needs** Node 22+ and Chrome, Edge or Chromium; ffmpeg is optional (WebP conversion).
- **Network:**
  - `scripts/photos.mjs` uses commons.wikimedia.org, upload.wikimedia.org and picsum.photos;
  - `scripts/icons.mjs` uses cdn.jsdelivr.net with pinned versions;
  - the generated pages load Google Fonts, which our site must not do: self-host the fonts.
- **Fit:** static HTML/CSS plus a plain-JS kit, not React. It is strictly for marketing and company sites, not for app UI or the explorer.
- **Copies its kit into the project** (`<skill>/assets` → project `assets/`) and forbids editing it. Its `assets/` folder is local only (see above).

## Stageshow (1.1.1)

React-only by design ("React and plain CSS"). It is used only inside the isolated island (C12.6).

Workflow (SKILL.md:32-42), in order:

1. Write the plan first.
2. Medium and place: still or animation, the page, the width, designed at the size it is shown. Ship a `compact` 358 px design.
3. Look: map the product tokens; theme, palette and fidelity (defaults: light, accent, standard).
4. Story: 3–5 beats and a payoff, 10–16 s.
5. Start from an example: film the closest "gold" example, copy its folder, read `references/craft.md`, replace the content, then frame it.
6. Screen: count the real strings (3–7), build with the kit, mark `data-target` / `data-cursor`.
7. Choreograph with the `Act` API.
8. Rehearse: set a `poster`, film the loop with `--gate` at the shown width and at 390. It must end with `rehearsal passed`. Then read `review.md` and write `REHEARSAL.md`.

Filming, run inside the skill (or the copied kit) folder after `npm install` and `npm run dev`:

```sh
node scripts/film.mjs "<preview>/?capture=<gold>" --select '#example' --still --out gold.png
node scripts/film.mjs '<url>' --select '.your-demo' --gate
node scripts/film.mjs '<url>' --select '.your-demo' --gate --width 390
node scripts/film.mjs '<url>' --select '.your-demo' --states --gate
```

Needs:

- Node ≥ 20.19.
- `playwright-core` ~1.48.2, driving the locally installed Chrome (`channel: 'chrome'`, or `CHROME_PATH`). It downloads no browser.
- React and react-dom ^18.3.1, lucide-react 0.468.0, Vite ^6.4.5. About 125 npm packages, all from registry.npmjs.org.

Output is PNG stills or contact sheets at 2× scale (default `shots/film.png`). There is no video output and no ffmpeg. The dev server allows `fs` access to the parent folder (`server.fs.allow: ['..']`): run it only on 127.0.0.1.

## GSAP skills (official, MIT)

| Skill | Covers |
|---|---|
| gsap-core | `gsap.to/from/fromTo/set`, eases, stagger, transform aliases incl. `svgOrigin`, `autoAlpha`, `gsap.defaults`, `gsap.matchMedia()` (responsive and `prefers-reduced-motion`) |
| gsap-timeline | `gsap.timeline()`, position parameter, labels, nesting, playback control |
| gsap-scrolltrigger | ScrollTrigger: scrub, pin, batch, `scrollerProxy`, `containerAnimation`, refresh and cleanup |
| gsap-plugins | registration; ScrollToPlugin, ScrollSmoother, **Flip**, Draggable, InertiaPlugin, Observer, SplitText, ScrambleText, DrawSVG, MorphSVG, MotionPath(+Helper), CustomEase, EasePack, CustomWiggle, CustomBounce, Physics2D, PhysicsProps, GSDevTools, PixiPlugin |
| gsap-performance | transforms over layout properties, `will-change`, read/write batching, `quickTo`, ScrollTrigger tips, cleanup |
| gsap-frameworks | Vue, Nuxt and **Svelte** (`onMount` with the returned cleanup, `gsap.context()` scoping). Its Svelte example predates runes; apply the same mount/revert rule with Svelte 5. |

- **Plugins are free.** All plugins, including the former Club ones, ship in the public `gsap` npm package with no auth token (gsap-plugins:17-20).
- **Skipped:** `gsap-react` (we don't use React outside the island) and `gsap-utils`.
- **Upstream typos.** gsap-frameworks:130/161 declares `type Plugins` twice, and gsap-scrolltrigger:235 has `Max.max`.

## Emil Kowalski skills

| Skill | Invocation |
|---|---|
| review-animations | **by name only** (`disable-model-invocation: true`): `/review-animations` |
| emil-design-eng, animate, improve-animations, find-animation-opportunities, animation-vocabulary, animation-performance, break-ui | Claude may load them on its own |

- **Fixed greeting.** When invoked with no question, each replies with one fixed sentence.
- **`improve-animations` is read-only on source.** It writes plans to `plans/` or `animation-plans/`. Its `execute` mode edits source through a subagent in a worktree.
- **`break-ui` edits files.** It adds dev-only fixtures and a "Demo data / Worst case" toggle to the project.
- **Dangling references.** Some point to skills we didn't install (`choreograph`, `pick-ui-library`, `animate-expo`, `prototype`); ignore them.

## Anthropic skills

- **frontend-design:** design-direction guidance, framework-neutral.
- **webapp-testing:** Playwright for Python.
  - `scripts/with_server.py` starts the servers given as `--server` strings (`shell=True`), waits for the port, then runs the command. Use it only with our own commands.
  - The examples write to `/tmp` and `/mnt/user-data/outputs`, which are Linux paths; change them on Windows.

## Svelte (svelte-core-bestpractices, official)

Svelte 5 runes guidance (`$state`, `$derived`, `$effect`, `$props`, snippets, attachments, context, async Svelte), with nine reference files. Documentation only; it runs nothing.

## Which examples assume React

| React or Motion code in the examples | Framework-neutral |
|---|---|
| stageshow (React by design); emil-design-eng, animate, review-animations, improve-animations, animation-performance (snippets using `motion/react`) | impeccable, design-taste-frontend (plain HTML/JS), frontend-design, webapp-testing, find-animation-opportunities, animation-vocabulary, break-ui (mentions JSX file names), all GSAP skills (gsap-scrolltrigger and gsap-plugins mention `useGSAP` in prose), svelte-core-bestpractices |

## Extra skills considered (2026-12-03)

| Candidate | Licence, last change | Decision | Reason |
|---|---|---|---|
| sveltejs/ai-tools `svelte-core-bestpractices` | MIT, last change 2026-10-03 | **installed** | Official Svelte team; Svelte 5 runes guidance we lacked; documentation only |
| sveltejs/ai-tools `svelte-code-writer` | MIT | skip | Wraps unpinned `npx @sveltejs/mcp`; the Svelte MCP server arrives in C0.3 instead |
| withastro/skills | no licence; README only | skip | Contains no skills; the Astro docs MCP server (C0.3) covers Astro |
| vercel-labs/agent-skills `web-design-guidelines` | repository unlicensed (the bundled guidelines are MIT) | skip | Fails "licensed"; Impeccable `audit` and `review-animations` already cover the review |
| jakubkrehel/skills (better-motion, better-colors, interface-review…) | MIT, 2026-11-19 | skip | Mostly overlaps Impeccable and Emil's skills; nothing specific to SVG data visualization |
| TanStack/charts skills (`ship-accessible-charts`, `design-a-chart`…) | MIT, 2026-11-07 | skip | Written for the TanStack Charts library; our explorer is a hand-drawn SVG graph |
| community d3 and SVG skills found by code search | mixed | skip | Unmaintained or unlicensed copies; none met all criteria |

No maintained, licensed skill for SVG data-visualization craft was found. Accessibility rules for the explorer will come from our own guardrails (C0.7).
