# ADR-0043 fast-check for the web workspace's property tests

Status: accepted · Date: 2026-12-05 · Chunk: C10.2

## Context
The C10.2 brief asks for property tests of the plot layout (ADR-0014): every module placed once or counted in one aggregate, the minimum spacing between marks, every mark inside its band and sector, and identical output when the input is shuffled. Examples alone cannot cover these. The Python side already uses Hypothesis for the same purpose. HC8 requires a new development dependency to be maintained and at least two weeks old, with its licence recorded. ADR-0039 keeps the supply chain small.

## Options and tradeoffs
- **(a) A seeded generator written by hand in the tests.** Gain: no package. Pay: no shrinking, so a failure arrives as a 400-module input that someone has to cut down by hand, and the generator code needs maintaining.
- **(b) fast-check, called through `fc.assert` inside Vitest's `it`.** Gain: generators and shrinking, and a failure reports its seed and path for replay. Pay: one package plus one transitive.
- **(c) As (b), plus @fast-check/vitest for `test.prop`.** Pay: a second package for syntax only.

Facts (checked 2026-12-05 from the npm registry, the installed packages and `gh api`):
- **fast-check 4.10.3:** MIT; repository dubzzz/fast-check; published 2026-11-18. 4.11.0 was published 2026-11-21T22:44Z, under two weeks before this date, so it is excluded.
- **Its only dependency** is pure-rand `^8.0.0`, which resolves to 8.4.2 (MIT, published 2026-07-10).
- **Install scripts:** neither package has an install, postinstall or prepare script, and neither has a gypfile. `web/.npmrc` sets `ignore-scripts=true` anyway.
- **Maintenance:** the repository was last pushed 2026-12-04, is not archived, and the package was modified 2026-11-27.
- **Maintainers:** both packages have one npm maintainer, so a single account is a single point of compromise.
- **API:** `fc.assert(property, { seed, numRuns })`, checked with context7 (`/dubzzz/fast-check`, v4.10.3 docs).

## Decision
(b), exact-pinned as a devDependency of `web/`, used only in `*.test.ts` under `web/src/plot/`.
- **A fixed seed** in every committed property, so `verify` and CI are reproducible. Seeds are tied to the fast-check version: a version bump may change which inputs a seed generates, and a test that then fails is a real finding, not noise.
- **Exploratory runs** with other seeds and more runs happen locally, outside the gates. C10.2 ran three extra seeds at 800 runs and the fixed seed at 2,000. A failing seed found that way becomes an explicit example test.
- **Explicit boundary examples** sit beside the properties (nothing at all, one module, one sector, one changed module, the depth cap), because a fixed seed may never generate them.

## Because
1. Honest results: the layout's invariants (nobody dropped, nothing upgraded) are checked over thousands of shapes, not only a handful of examples.
2. Determinism: fixed seeds keep the gates reproducible.
3. Supply chain: two MIT packages with no install scripts, used at test time only.

## Second opinion
The reviewer agreed with changes and preferred (b) over (a), because shrinking matters for geometry failures. Adopted: this ADR records the licences, dates, the transitive dependency, the single maintainer, the install-script check and the excluded 4.11.0, and explicit boundary cases sit beside the properties. The reviewer also suggested an optional random-seed switch for local runs. It is not built: local runs edit the seed by hand, which is enough for now.

## Consequences
- The explorer build never includes fast-check: no app code imports it, and `check-explorer` measures the JS budget.
- Future web property tests use the same pattern: a fixed seed and boundary examples.

## Revisit when
fast-check changes its licence or gains an install script, its repository goes quiet for a year, or Vitest ships property testing of its own.
