# Potential change impact (risk model)

Status: design, C1.4. This file replaces SPEC §5 F5's factor table (A31). The level thresholds, the determinism rule and the "every factor shown" rule of SPEC §5 F5 are kept. Code calls it "risk" internally (`analysis/risk.py`); every output calls it **potential change impact** (A15). Numbers are policy values (DATA_MODEL.md §10). ADR-0009 decided this model (D9), and ADR-0016 superseded it for active `__init__` changes, with the changes applied below.

## 1. What the score is

This paragraph is quoted verbatim in every report, in the comment, the job summary and the explorer:

> **Potential change impact** summarises, from 0 to 100, how far this change reaches through the repository's import graph: how many modules import the changed code, how central the changed modules are, how many changed, whether a test imports them, and structural signals such as an import that no longer resolves. It is not the chance that the change contains a defect, it is not a judgement of code quality, and it is not advice to merge or not to merge. Its weights are uncalibrated: no defect data was used to choose them.

## 2. Formula

```text
pre_floor = Σ points(f)  for the six factors f                  (0…100)
score     = clamp(0, 100, max(pre_floor, floor_minimum))         floors: §4
level     = low (0–29) · medium (30–59) · high (60–100)          SPEC §5 F5, fixed
points(f) = weight(f) × num(f) // den(f)     with 0 ≤ num ≤ den, integer floor division
                                           (each factor rounded once, down: Σ points = pre_floor)
```
- **Integer arithmetic.** Each factor's normalised value in [0, 1] is held as an exact fraction `num/den`, and points are computed from that fraction with integer floor division. The report's `normalised` field is `num × 1000 // den`, for display only. There are no floats and no `math.log` (§6). The weights sum to 100, so `pre_floor ≤ 100`; the clamp is a guard.
- **When nothing is scored.** A PR that changes no Python **source** module (docs only, tests only, non-`.py` only) scores 0, level low. The report says "No Python source module changed; no impact was scored" in place of the factor table, but the factors are still in `report.json`, all at 0.

**Inputs.** These are counted over **source** nodes only (`Role.SOURCE`, A3) and over followed edges (`confirmed` and `conditional`, §5), with two exclusions (ADR-0009):
- `package_init_only` dependents and package-init edges never count in `direct` or `fan_in`. They count in `A` when the `__init__.py` their package-init edge targets is an **actively** changed file or an affected node that is not itself package-init-only, so it executes changed code. Inert means only constant docstrings or constant assignments to a closed list of dunder names, compared as an ordered sequence; added, deleted or unparsable `__init__` files are active (ADR-0016). The reach reason states how many of `A` count only this way;
- `type_checking_only` dependents, and edges whose only reason is `type-checking`, are listed but never counted (ADR-0006). Their number is in the factor detail.

The inputs:
- `N`: the number of source nodes that exist **at the merge-base**, plus ghosts. Files added by the PR cannot dilute reach.
- `C`: the changed source modules. `C_live` is `C` without deletions.
- `direct`: the affected source modules at 1 hop.
- `A`: all affected source modules, at any hop.
- `fan_in(m)`: the number of distinct source modules with a counted `import` edge to `m`, measured at head. The hub population is the merge-base source nodes, as for `N`.

## 3. The six factors

| # | Factor (id) | Weight | num / den | Saturates at |
|---|---|---|---|---|
| 1 | Direct reach (`direct_reach`) | 25 | `bitlen(min(direct, 32))` / `bitlen(32)` = steps / 6 | 32 direct dependents |
| 2 | Transitive reach (`transitive_reach`) | 20 | `min(100·A, 25·D)` / `25·D`, where `D = max(N, 40)` | A = 25% of `D` |
| 3 | Hub position (`hub_position`) | 15 | `below` / `max(1, N − 1)`, where `below` = number of other source nodes with `fan_in < max fan_in over C` | above every other module |
| 4 | Change breadth (`change_breadth`) | 10 | `bitlen(min(|C|, 16))` / `bitlen(16)` = steps / 5 | 16 changed modules |
| 5 | Test gap (`test_gap`) | 15 | `min(u, 3)` / 3, where `u` = modules in `C_live` that no test imports (ADR-0008) | 3 untested modules |
| 6 | Structural flags (`structural_flags`) | 15 | `min(15, Σ flag points)` / 15 | 15 points |

`bitlen(n)` is Python's `int.bit_length()`: 0→0, 1→1, 2–3→2, 4–7→3, 8–15→4, 16–31→5, 32→6.

### 3.1 Direct reach
- **Formula.** Each doubling of direct dependents adds one step, up to six steps at 32.
- **Why log steps.** The first few direct dependents are what a reviewer can still check by hand. Going from 40 to 80 dependents changes little for the reviewer, but going from 1 to 2 doubles the work.
- **Rewards:** changes nobody imports. **Punishes:** changes imported widely.
- **How it can mislead.** Module-level granularity counts an importer that only uses an untouched function (SPEC §15 weak point 1). A module with 31 dependents and one with 16 score the same.
- **Reason string:** `"{n} modules import a changed module directly ({k} of them conditionally)."`; the parenthesis only when k > 0, and "module imports" when n = 1 (`reporting/risk.py`, C7.4).

### 3.2 Transitive reach
- **Formula.** The affected share of the repository, saturating when a quarter of it is affected. The denominator is at least 40, so a 6-module repository does not reach full points from 2 affected modules.
- **Why a share.** Ten affected modules mean little in a 4,000-module repository and a lot in a 20-module one.
- **Rewards:** isolated changes. **Punishes:** changes at the bottom of deep chains.
- **How it can mislead.** In a repository with fewer than 40 modules, reach is understated by design. Long chains of thin re-exports inflate the count.
- **Reason string:** `"{A} of {N} source modules import a changed module directly or through other modules."`, plus `" ({p} of them only through package initialisation)"` when p > 0 (ADR-0016).

### 3.3 Hub position
- **Formula.** The percentile of the most-imported changed module, by fan-in among the other source modules. A module with fan-in 0 scores 0.
- **Ties and edge cases (C7.3).** Fan-in counts distinct source modules with a followed `import` edge (not package-init, not type-checking-only) at head. When several changed modules share the highest fan-in, the hub is the smallest path. Unchanged modules that tie with it are not below it; when its fan-in is above 0, every other changed module counts below it, the number counted only because it changed is the detail `also_changed`, and the reason says so (ADR-0027, so that P3 holds). A hub absent from the merge-base population (an added or renamed-to path) is compared with every population module, and `below` is capped at `max(1, N − 1)`. With no changed source module, or an empty population, `below` is 0.
- **Why a percentile.** It ranks the changed module against this repository's own structure, so a fan-in of 5 counts for more in a flat repository than in one full of hubs.
- **Rewards:** changes away from central modules. **Punishes:** edits to shared utilities.
- **How it can mislead.** In a small repository, any module with one importer can rank above most others (example R0). Counting the other changed modules overlaps change breadth: a wide change in a flat repository ranks higher (ADR-0027). It counts importers, not how much of the module they use.
- **Reason string:** `"{module} is imported by {f} modules; {below} of the {others} other source modules are imported by fewer."`, with `" or changed with it ({k} of them counted as changed)"` before the full stop when k > 0 (ADR-0027) (C7.4: the earlier percentage read "more than 100%" at full points; the counts are exact.)

### 3.4 Change breadth
- **Formula.** Log steps over the number of changed source modules, including deleted and renamed ones.
- **Why.** More changed modules means more independent seeds of impact. Log steps keep large mechanical PRs from dominating.
- **Rewards:** focused PRs. **Punishes:** sweeping refactors (which is intended).
- **How it can mislead.** A rename across 30 files counts the same as 30 real changes. Line counts are deliberately ignored (§6).
- **Reason string:** `"{c} Python source modules changed."`

### 3.5 Test gap
- **Formula.** The count of live changed source modules (`no_importing_test`) that no test file reaches through followed edges whose intermediate nodes are only `__init__.py` re-export hops, saturating at 3 (ADR-0008). Edges with reason `local`, `guarded` or `lazy` (ADR-0024) count, as they do for reach. Name matches and `type-checking` edges do not count.
- **Why a count rather than the share the brief proposed.** A share falls when a tested module is added to the change, which breaks monotonicity (§7 P3). A saturating count cannot fall.
- **Rewards:** changed modules that a test imports. **Punishes:** untested changes.
- **How it can mislead.** A test that imports a module may not touch the changed lines (SPEC §5 F4), and a test that loads the module dynamically is not seen. Deleted modules are excluded, since they no longer exist.
- **Reason string:** `"{u} changed source modules have no test file that imports them."`, or `"Every changed source module has a test file that imports it."` when u = 0.

### 3.6 Structural flags

Each flag counts once (present or absent). Flags are raised only by changed **source** files, plus packaging files, so that adding a test never raises the score (§7 P4).

| Flag | Points | Raised when |
|---|---|---|
| `import-no-longer-resolves` | 8 | a finding of that code exists (DATA_MODEL.md §6) |
| `init-changed-with-dependents` | 5 | a changed `__init__.py` with an inert change has at least one importer of any kind, package-init edges included |
| `init-changed-active` | 8 | the same, but the change is active (ADR-0016); replaces the 5-point flag |
| `packaging-changed` | 4 | `pyproject.toml`, `setup.py`, `setup.cfg`, `MANIFEST.in`, `tox.ini` or `requirements*.txt` changed |
| `parse-failed-in-change` | 5 | a changed source file is `NotParsed` at head |
| `dynamic-import-in-change` | 3 | a changed source file has a `dynamic-import` diagnostic or a `dynamic-literal` edge |

- **Why fixed points.** Each flag is a yes/no structural signal that is not captured by graph counts. The cap stops the flags from outweighing reach.
- **Reason string:** `"Flags: {comma-separated flag names}."`, or `"No structural flags."`

## 4. Floor

| Floor id | Condition | Minimum |
|---|---|---|
| `import-no-longer-resolves` | at least one `import-no-longer-resolves` finding not caused by roots changed in the PR (ADR-0007) | 30 (medium) |
| `analysis-truncated` | any limit dropped or skipped nodes (`too-many-files`, or `limit-hit` with detail `max_total_parse_bytes`; report-list caps do not count, since the score reads uncapped counts), or a strong `possibly-internal` match names a changed module's package (ADR-0015, strong as ADR-0026 defines it); the score is then a **lower bound** and the report says so | 30 (medium) |

A module that still imports a deleted or renamed module is the clearest potential impact this tool can see, so it must never sit in the low band. A cut analysis cannot claim LOW either. `Floor.applied` is true when the condition holds. Whether the floor raised the score is visible as `score > pre_floor`.

## 5. Conditional edges count fully

**Decision.** Conditional edges (`try`, `if`, function-local, lazy, ambiguous, literal dynamic, attribute-or-submodule) count fully in reach and fan-in. Edges whose only reason is `type-checking` are listed but not counted (ADR-0006, ADR-0009), and the reason string reports how many of the counted dependents are only conditionally reachable.

> **Tradeoff: full weight.** Gain: one integer rule. A dependent hidden under `try:` or inside a function is still a place the reviewer may need to look, and the score measures potential reach, not runtime certainty. Pay: a lazy import in a rarely used function counts like a top-level one. `TYPE_CHECKING`-only importers were the bigger inflation risk, so they are excluded. Alternatives: half weight, which brings fractions and is hard to explain in one sentence; or zero, which hides real dependents and leaves the score depending on code style. Checked: no external facts. Decided in ADR-0006 and ADR-0009 after a second opinion.

## 6. Why this shape

> **Tradeoff: additive and saturating.** Gain: every point belongs to one named factor (P5), a reviewer can recompute the score from the table, and each factor's ceiling is visible. Pay: interactions are ignored; a well-tested hub change gets the same hub points as an untested one. Multiplicative models make one zero factor erase the rest and cannot be shown as a sum. Learned weights need labelled defect data, which we do not have (SPEC §5 F5: "not calibrated"), and would turn the score into a prediction (HC3). Reversible by an ADR, since the weights are policy.

> **Tradeoff: fan-in percentile, not betweenness or PageRank.** Gain: O(V + E), integer-exact, and explainable in one sentence ("imported by 9 modules, more than 90% of the rest"). Pay: it ignores how central the importers themselves are. Betweenness costs O(V·E) on 5,000 nodes, and PageRank needs floating-point iteration to a tolerance, which breaks byte identity across builds and cannot be explained to a reviewer (HC4). Checked: no external facts; the complexity figures are textbook.

> **Tradeoff: integer log steps, not `log2`.** Gain: `bit_length` is exact and the same on every platform. Pay: the steps are coarse (16–31 share a step). Floating-point `math.log2` results are not guaranteed identical across libm implementations, and rounding them at a boundary could flip a point.

**Why lines changed were dropped (SPEC §5 F5 `lines_changed`).** Line counts measure editing effort, not structural reach. They reward splitting a change into many PRs and punish reformatting. They stay in the report as `ChangedFile` data, but carry no points.

## 7. Properties (each becomes a property test, C1.7)

- **P1 Bounded.** `0 ≤ points(f) ≤ weight(f)` for every factor, and `0 ≤ score ≤ 100`.
- **P2 Deterministic.** The same graph, change set and policy give the same `Risk`, byte for byte, in any input order. Hypothesis permutes node and edge insertion order.
- **P3 Monotone in change.** The score never decreases when we:
  - add an importer of a changed module;
  - add a changed source module that was **not** previously affected;
  - add a flag.

  **Known exception.** When a module that was already affected becomes changed, it leaves the affected set (SPEC §5 F3), so reach factors can fall. The test asserts that the drop is bounded by `points(direct_reach) + points(transitive_reach)` before the change.
- **P4 Monotone in tests.** Adding a test file, or a confirmed import from a test to a changed module, never raises the score.
- **P5 Attributable.** `pre_floor == Σ factor.points`. Every factor appears exactly once, in the fixed order of §3, including those with 0 points. `score == max(pre_floor, applied floor minimums)`, clamped.
- **P6 Saturation.** Raising any input beyond its saturation point leaves that factor's points unchanged.
- **P7 No source change gives 0.** If `C` is empty, every factor is 0 and `score == 0`.

## 8. Configuration

**Overridable** in `[tool.prscope.risk]` from the configuration snapshot (A7):

```toml
[tool.prscope.risk]
weights = { direct_reach = 25, transitive_reach = 20, hub_position = 15, change_breadth = 10, test_gap = 15, structural_flags = 15 }
direct_saturation = 32          # ≥ 1
reach_min_denominator = 40      # ≥ 1
reach_saturation_percent = 25   # 1…100
breadth_saturation = 16         # ≥ 1
test_gap_saturation = 3         # ≥ 1
flag_points = { import_no_longer_resolves = 8, init_changed_with_dependents = 5, init_changed_active = 8, packaging_changed = 4, parse_failed_in_change = 5, dynamic_import_in_change = 3 }
```

**Validation:**
- Every value must be an integer ≥ 0, each flag's points at most 100, each saturation from 1 to 1,000,000 and `reach_saturation_percent` from 1 to 100.
- `weights` must name all six factors and **sum to exactly 100**. Otherwise the whole `weights` table is **rejected**, the defaults are used and `config-invalid` (detail `risk.weights`) is recorded. We do not renormalise: renormalising would invent fractional weights the maintainer never wrote, and would silently change the meaning of every factor.
- Any other invalid key falls back to its own default with `config-invalid`.
- Unknown keys are ignored with `config-invalid`.

**Fixed:** the level thresholds (SPEC §5 F5), the floors, the factor list and the followed bases.

**Follow-up, not now:** critical-path patterns, such as extra points when `auth/**` changes. They are SPEC §13 "configurable risk policies" and need a design for how path globs interact with P3.

## 9. Worked examples (golden tests)

These numbers become golden tests of `analysis/risk.py` with hand-built inputs (SPEC §11 "risk algorithm in isolation"). Each cell shows `points (normalised ‰)`. They were computed with integer arithmetic exactly as in §2.

| # | Scenario | Inputs | Direct 25 | Reach 20 | Hub 15 | Breadth 10 | Gap 15 | Flags 15 | Pre | Score |
|---|---|---|---|---|---|---|---|---|---|---|
| R0 | SPEC §2: `auth.py` modified | N 6, direct 3, A 4, `auth` fan-in 3 above all 5 others, \|C\| 1, `test_auth` imports `auth` | 8 (333) | 8 (400) | 15 (1000) | 2 (200) | 0 (0) | 0 (0) | 33 | **33 medium** |
| R1 | Leaf in a large repository | N 2,000, `reports/csv_util.py` changed, fan-in 0, only a name-matched test | 0 (0) | 0 (0) | 0 (0) | 2 (200) | 5 (333) | 0 (0) | 7 | **7 low** |
| R2 | Hub in a small repository | N 12, `core/config.py` changed, imported by 9, A 11, next-highest fan-in 3, imported by its test | 16 (666) | 20 (1000) | 15 (1000) | 2 (200) | 0 (0) | 0 (0) | 53 | **53 medium** |
| R3 | Docs-only PR | `README.md`, `docs/usage.md`; \|C\| 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | **0 low**, "No Python source module changed" |
| R4 | Deleted module still imported | N 60 (incl. ghost), `legacy/csv.py` deleted, `reports.py` still imports it, 40 of 59 others have fan-in 0 | 4 (166) | 1 (66) | 10 (677) | 2 (200) | 0 (0) | 8 (533) | 25 | **30 medium** (floor) |
| R5 | Twenty leaves, no dependents | N 300, 20 changed modules with fan-in 0, 5 with no importing test | 0 (0) | 0 (0) | 0 (0) | 10 (1000) | 15 (1000) | 0 (0) | 25 | **25 low** |
| R6 | Test-only PR | `tests/test_users.py`, `tests/conftest.py`; \|C\| 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | **0 low**; the related tests and conftest scope are still listed |
| R7 | Version bump in a root `__init__.py` | 500 source modules all reach `app/__init__.py` only through package-init edges; `pyproject.toml` also changed; `tests/test_version.py` imports `app` | 0 (0) | 0 (0) | 0 (0) | 2 (200) | 0 (0) | 9 (600) | 11 | **11 low** |
| R8 | Active `__init__` change | N 420; `mypkg/__init__.py` gains `from . import _compat` and a call; 400 dependents reach it only through package-init edges; no test imports it | 0 (0) | 20 (1000) | 0 (0) | 2 (200) | 5 (333) | 8 (533) | 35 | **35 medium** |
| R8b | R8 with one test | as R8, plus `tests/test_sub.py` doing `from mypkg.sub import f` (a package-init edge to the changed `__init__`) | 0 (0) | 20 (1000) | 0 (0) | 2 (200) | 0 (0) | 8 (533) | 30 | **30 medium** |

**How each number arises:**
- **R0:**
  - direct: bitlen(3) = 2, so 25·2 // 6 = 8;
  - reach: D = max(6, 40) = 40 and num = min(400, 1000), so 20·400 // 1000 = 8;
  - hub: below = 5 (users 1, payments 0, admin 0, notifications 0, main 0), so 15·5 // 5 = 15;
  - breadth: bitlen(1) = 1, so 10·1 // 5 = 2.

  SPEC §2 gave 43 under the old table; the level, medium, is unchanged (A31).
- **R1:**
  - breadth gives 2;
  - test gap: u = 1, because name matches never count (ADR-0008), so 15·1 // 3 = 5.

  Nothing imports the module, so reach and hub are 0.
- **R2:**
  - direct: bitlen(9) = 4, so 25·4 // 6 = 16;
  - reach: num = min(1100, 1000) = 1000, so 20;
  - hub: all 11 others have fan-in ≤ 3 < 9, so 15.

  This shows the small-repository effect of §3.3.
- **R4:**
  - direct: bitlen(1) = 1, so 25 // 6 = 4;
  - reach: num = 100 and den = 25·60 = 1500, so 20·100 // 1500 = 1;
  - hub: 15·40 // 59 = 10;
  - breadth: 2;
  - test gap: `C_live` is empty, so 0;
  - flags: 8.

  The total is 25; the floor lifts it to 30.
- **R5:**
  - breadth: bitlen(min(20, 16)) = 5, so 10;
  - test gap: min(5, 3) = 3, so 15.
- **R7:** every dependent is `package_init_only`, so direct, reach and hub count none of them (ADR-0009). Breadth gives 2, and the flags `init-changed-with-dependents` 5 + `packaging-changed` 4 give 9. The total is 11.
- **R8:** the change is active (ADR-0016), so the 400 package-init-only dependents count in `A`: D = max(420, 40) = 420 and num = min(40,000, 10,500), so transitive reach is 20. Breadth gives 2, the test gap 5 and `init-changed-active` 8. The total is 35. In R8b, the test reaches the changed `__init__` directly, so the gap is 0 and the total is 30. R7, a pure version bump, stays at 11. Honest limit: in a 4,000-module repository the same change reaches 10 %, so reach gives 8 and the total is 23, low.
- **Cross-check.** The DATA_MODEL.md §11 example, with `auth.py` modified and `notifications.py` deleted while still imported, scores 8 + 8 + 15 + 4 + 0 + 8 = **43 medium**. The floor holds without effect.
