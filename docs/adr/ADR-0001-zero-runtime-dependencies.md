# ADR-0001 Zero runtime dependencies, one pinned Python per release

Status: accepted · Date: 2026-12-03 · Chunk: C1.6

## Context
D1 asks what the Python package may depend on at run time and which Python runs it. The job reads hostile PRs (HC2) and the privileged job holds a write token (HC5). HC6 requires zero runtime dependencies. Determinism (HC4, A16) depends on the interpreter: `ast` grammar and `sys.stdlib_module_names` vary by minor version. SPEC §6 lets the analysed syntax follow the running Python.

## Options and tradeoffs
- **(a) Standard library only.** Own adjacency lists and BFS, the git CLI through one runner, `tomllib`, `urllib.request`. Gain: nothing to resolve or install per run, and no third-party code beside the token. Pay: about 600 lines we own (graph, REST client, validator). Reverse: cheap, since a dependency could be added later.
- **(b) NetworkX, GitPython, requests.** Gain: less code. Pay: install time on every run, and supply-chain exposure in both jobs. GitPython wraps the same git CLI and had an option-injection RCE (CVE-2022-24439, as reported by the second opinion; not checked by us). Reverse: hard once APIs leak into the model.
- **(c) Vendor small libraries.** Gain: no install. Pay: frozen copies whose CVEs and licences we must track (HC8).
- **(d) As (a), but the action runs "newest stable" Python from the runner image.** Gain: newest syntax. Pay: the runner image moves under `ubuntu-latest`, so the same commits can give a different report.

Facts:
- **Checked (context7 `/python/cpython`):**
  - `tomllib` is new in 3.11;
  - `sys.stdlib_module_names` is new in 3.10;
  - `ast.parse` `feature_version` is "best-effort";
  - `add_header` headers follow redirects.
- **Not checked:** per-run install time of (b).

## Decision
(a), with the package supporting Python ≥ 3.11. Both composite actions always run `actions/setup-python@<sha>` with an explicit minor version, which defaults to the newest stable minor at release time and is changed only by a PRScope release. An optional `python-version` input exists, and the value used is recorded in the report.

## Because
1. Security: no third-party code runs beside the token or the hostile input.
2. Determinism: an explicit, recorded interpreter instead of whatever the runner image ships.
3. Simplicity: our graphs are small enough for dict-based BFS (SPEC §6 stack table).

## Second opinion
The reviewer agreed with changes. Adopted:
- always run pinned `setup-python`; this fixes THREAT_MODEL §5.2, which said "only if older than 3.11";
- record the full Python version **and the git version** in `report.tool`, and add the git version to the determinism tuple (A16);
- add a `python-version` input that defaults to the newest minor, not the oldest;
- golden tests normalise the version fields;
- the Limitations section always states "analysed with Python 3.x; files using newer syntax appear as not parsed".

Not adopted: a diagnostic that *detects* newer syntax. A `SyntaxError` cannot be attributed to a grammar version reliably (HC3: no guessing), so the fixed Limitations line is used instead.

## Consequences
- C2.1: `pyproject.toml` has no `dependencies`.
- C3–C8: we write the BFS, the git runner, the TOML loader and the REST client.
- C8.5: the actions pin `setup-python`.
- Patch-level Python differences are recorded but outside the byte-identity promise.

## Revisit when
Owning a component costs more than about a week a year, or a standard-library module we use is deprecated.
