# Progress

Tick an item in the same commit that completes it (atomic-commit skill). Times are in hours. "Planned" is set at the start of a chunk, and "actual" when it closes. A chunk more than 50% over its plan cuts from the safe-to-cut list in CLAUDE.md, recorded under "Cuts".

## C0 foundation
Time: planned 1.5 / actual 1.0. Measured from git and file timestamps: the C0 plan began about 17:05 +0600; first commit 17:09; last C0 commit 18:00; close 18:05.
- [x] C0.1 environment + repo
- [x] C0.2 design skills
- [x] C0.3 MCP servers + reviewer
- [x] C0.4 repo graph
- [x] C0.5 CLAUDE.md + workflow skills
- [x] C0.6 decision-record skill
- [x] C0.7 guardrails + logs

## C1 system design
Time: planned 8 / actual —
Gate: G0 (design complete and reviewed)
- [x] C1.1 architecture + amendments
- [x] C1.2 import resolution
- [ ] C1.3 data model + policy
- [ ] C1.4 risk model
- [ ] C1.5 threat model
- [ ] C1.6 decisions D1–D14 and ADRs
- [ ] C1.7 test strategy
- [ ] C1.G gate G0

## C2 scaffold
Time: planned 5 / actual —
- [ ] C2.1 project + package
- [ ] C2.2 verify + static-only scan
- [ ] C2.3 fixture repository builder
- [ ] C2.4 CLI walking skeleton
- [ ] C2.5 CI

## C3 git layer
Time: planned 6 / actual —
Gate: G1
- [ ] C3.1 model types
- [ ] C3.2 git runner
- [ ] C3.3 changes
- [ ] C3.4 snapshots
- [ ] C3.5 CLI wiring
- [ ] C3.G gate G1

## C4 parsing
Time: planned 6 / actual —
Gate: G2
- [ ] C4.1 import records
- [ ] C4.2 guarded parse
- [ ] C4.3 import extraction
- [ ] C4.4 context and dynamic imports
- [ ] C4.5 cache + explain
- [ ] C4.G gate G2

## C5 resolution and graph
Time: planned 8 / actual —
Gate: G3 (the product's engine agrees with tools/repo_graph on every Python edge of this repository)
- [ ] C5.1 roots + module index
- [ ] C5.2 absolute imports
- [ ] C5.3 relative imports
- [ ] C5.4 dependency graph
- [ ] C5.5 graph command + self-check
- [ ] C5.G gate G3

## C6 blast radius
Time: planned 6 / actual —
Gate: G4
- [ ] C6.1 reverse traversal
- [ ] C6.2 path basis
- [ ] C6.3 deleted + renamed
- [ ] C6.4 changed-set semantics
- [ ] C6.5 pipeline + why
- [ ] C6.G gate G4

## C7 tests and risk
Time: planned 6 / actual —
Gate: G5
- [ ] C7.1 test classification
- [ ] C7.2 heuristics
- [ ] C7.3 risk factors
- [ ] C7.4 score
- [ ] C7.5 configuration
- [ ] C7.G gate G5

## C8 report and action
Time: planned 10 / actual —
Gate: G6
- [ ] C8.1 report.json + validator
- [ ] C8.2 Markdown
- [ ] C8.3 summary + render + policy exit
- [ ] C8.4 publisher
- [ ] C8.5 actions + workflows
- [ ] C8.6 sandbox end to end
- [ ] C8.7 dogfood
- [ ] C8.G gate G6

## CD1 Claude Design
Time: planned 6 / actual —
- [ ] CD1.0 references
- [ ] CD1.1 directions and choice
- [ ] CD1.2 full system
- [ ] CD1.3 craft and motion
- [ ] CD1.4 critique
- [ ] CD1.5 handoff summary

## C9 design system
Time: planned 8 / actual —
- [ ] C9.1 web scaffold + context
- [ ] C9.2 tokens + fonts
- [ ] C9.3 mark grammar + primitives
- [ ] C9.4 motion language
- [ ] C9.5 lab + shots + design-language skill
- [ ] C9.6 critique 1

## C10 explorer
Time: planned 12 / actual —
- [ ] C10.1 data contract
- [ ] C10.2 plot layout
- [ ] C10.3 plot rendering
- [ ] C10.4 inspector
- [ ] C10.5 list view + filters
- [ ] C10.6 score + tests + findings + key
- [ ] C10.7 states
- [ ] C10.8 single file + embedding

## C11 site
Time: planned 6 / actual —
- [ ] C11.1 shell + home
- [ ] C11.2 docs
- [ ] C11.3 live demo
- [ ] C11.4 build + deploy

## C12 motion and craft
Time: planned 10 / actual —
Gate: G7
- [ ] C12.1 motion plan
- [ ] C12.2 the sounding
- [ ] C12.3 course line
- [ ] C12.4 score + micro-interactions
- [ ] C12.5 scroll narrative
- [ ] C12.6 Stageshow demos
- [ ] C12.7 motion review
- [ ] C12.8 critique 2 + polish
- [ ] C12.G gate G7

## C13 release
Time: planned 8 / actual —
Gate: G8
- [ ] C13.1 accessibility
- [ ] C13.2 performance
- [ ] C13.3 security review
- [ ] C13.4 spec coverage + audit
- [ ] C13.5 README + docs
- [ ] C13.6 packaging
- [ ] C13.G gate G8
- [ ] C13.7 release

## Decisions
Starting positions from the C0 brief and the C0 plan. Each is to be decided in C1.6, with an ADR where the decision-record skill applies.

| ID | Question | Starting position | Status |
|---|---|---|---|
| D1 | Python version and runtime dependencies | Python 3.11+, zero runtime dependencies | to be decided in C1.6 |
| D2 | Where analysed code is read from | git objects at the merge-base and the head, never the working tree | to be decided in C1.6 |
| D3 | Workflow topology | unprivileged analyze job on pull_request; separate privileged publish job on workflow_run rendering from validated JSON | to be decided in C1.6 |
| D4 | Where configuration is read from | the base (merge-base) commit, so a PR cannot change its own scoring | to be decided in C1.6 |
| D5 | Repository visibility | public `prscope` from the first push; `prscope-sandbox` private | to be decided in C1.6 |
| D6 | Licence | MIT | to be decided in C1.6 |
| D7 | Comment identity | marker `<!-- PRSCOPE_REPORT -->` plus bot author check, oldest match updated | to be decided in C1.6 |
| D8 | Edges to parent package `__init__.py` | kept, labelled as package-init edges; whether they count toward scoring is to be decided | to be decided in C1.6 |
| D9 | Python used to parse analysed code | package supports 3.11+; the action runs the newest stable Python; parse failures listed prominently | to be decided in C1.6 |
| D10 | Single source of output | report.json validated against a schema; every renderer and web/ reads only it | to be decided in C1.6 |
| D11 | Basis vocabulary | confirmed, conditional, heuristic, not analysed; weakest edge wins; heuristics not traversed | to be decided in C1.6 |
| D12 | Scoring model | SPEC Feature 5 factors and caps; 43/MEDIUM as the anchor example | to be decided in C1.6 |
| D13 | Frontend stack | Svelte 5 and Astro, static output | to be decided in C1.6 |
| D14 | Explorer delivery | prebuilt self-contained HTML shipped as package data, generated by the CLI, never in the comment, pruned to the affected subgraph with a size cap | to be decided in C1.6 |

## Cuts
(none yet)

## Follow-ups
- Publish PRScope to PyPI.
- ~~Run `gh auth refresh -s workflow` before the first push that adds `.github/workflows/`~~ Done: `gh auth status` lists the `workflow` scope (C0 close).
- Decide in C1 whether to narrow the repo-graph `urllib` rule to `urllib.request` (second opinion, C0.4).

## Errata
History is never rewritten; known faults in pushed commits are recorded here.
- **Subjects over the 72-character limit.** Six subjects are longer than the CLAUDE.md format allows:
  - 64bc00f (90 characters);
  - 1c36af3 (82);
  - 0e8a869 and 222d27f (75 each);
  - 047b056 and d3f4e40 (80 each).

  All were the headers dictated for C0. From C1 on, subjects stay at 72 characters or fewer, and a part a/b commit gets a distinct subject.
- **Older body format.** 64bc00f through 222d27f predate the bulleted body format set in CLAUDE.md at C0.5. They use prose paragraphs under the same headings (Chunk, What, Why, Alternatives, How verified, Notes).
- **Commits over the ~200-line rule:**
  - 0e8a869: 1,025 lines, the repo-graph tool in one part;
  - 779aada: 316 lines, where the C0.5 brief asked for one commit;
  - d3f4e40: 351 lines of templates.

  Vendored and generated files are excluded from these counts.
- **Wrong line count.** The cf09761 body says CLAUDE.md is 169 lines; it was 168.
- **No PROGRESS tick in C0.1–C0.6.** Those commits have none because docs/PROGRESS.md was only created in C0.7 (d3f4e40), which ticked all seven.
