# PRScope Build Specification

**Status:** Draft for implementation
**Audience:** The senior engineer building the MVP
**Scope:** Python repositories on GitHub, analysed inside GitHub Actions

This document defines what PRScope is, what the MVP must do, and how to tell when it is done. Other documents refer to its sections by number, so the numbering and titles below are fixed.

Wording used throughout:

- **Changed file:** a file the pull request adds, modifies, deletes or renames.
- **Dependent:** a file that imports another file, directly or through a chain of imports.
- **Affected:** a dependent of a changed file. "Affected" always means *potentially* affected. PRScope never claims that an affected file is broken.
- **Internal import:** an import that resolves to a Python file inside the repository being analysed.

---

## 1. Product Overview

### Problem

A reviewer looking at a pull request sees the lines that changed. They do not see which other parts of the codebase import those lines. A two-line change to an authentication helper can sit underneath a dozen modules, while a large change to a leaf script may touch nothing else. Reviewers have to work out this context by hand, usually by searching the codebase, and they often skip it.

### What PRScope does

PRScope is a lightweight, open-source GitHub tool for Python repositories. On every pull request it:

1. Detects which Python files the pull request changed.
2. Parses every Python file in the repository with Python's `ast` module and builds the repository's internal import graph. Repository code is never executed or imported.
3. Finds the modules that depend on the changed files, directly and transitively.
4. Finds test files that are related to the changed or affected modules, using documented heuristics.
5. Computes a transparent, deterministic risk score that shows how each factor contributed.
6. Publishes one Markdown report as a pull-request comment and updates that same comment on later pushes.

### Core proposition

> Understand the potential impact of a pull request before merging it.

PRScope reports **potential impact, never guaranteed breakage**. A file that imports a changed module may be completely unaffected by the change. Every report must say this in plain words (see Feature 6).

### Constraints

- Runs entirely inside GitHub Actions on the repository's own runner.
- Uses no LLM, no paid API, no hosted backend and no external database.
- The only network calls are to the GitHub REST API of the repository's own GitHub instance, made with the workflow's `GITHUB_TOKEN`.
- No state is kept between runs except the pull-request comment itself.
- Prefers the Python standard library. The MVP should have no third-party runtime dependencies.

### What static analysis cannot know

PRScope works from source text and import statements. It cannot know:

- whether a change alters behaviour that a dependent actually uses;
- which imports run at runtime when imports are built dynamically, for example with `importlib.import_module(name)` where `name` is computed;
- which code a test exercises at runtime;
- effects that travel through configuration, databases, network calls, plugins, entry points or framework registration such as decorators and signals.

The report lists these limitations rather than implying they are covered.

---

## 2. Example User Scenario

### Repository

```text
example-repo/
├── pyproject.toml          # [tool.prscope] source_roots = ["src"]
├── src/
│   ├── auth.py
│   ├── users.py
│   ├── payments.py
│   ├── admin.py
│   ├── notifications.py
│   └── main.py
└── tests/
    ├── test_auth.py
    ├── test_users.py
    └── test_payments.py
```

`src` is the source root, so `src/auth.py` is the module `auth`. Tests run with `src` on the import path.

### Imports

```python
# src/users.py
from auth import verify_token

# src/payments.py
from auth import require_login

# src/admin.py
import auth

# src/notifications.py
import smtplib          # standard library, not part of the internal graph

# src/main.py
from users import get_user

# tests/test_auth.py
from auth import verify_token

# tests/test_users.py
from users import get_user

# tests/test_payments.py
from payments import charge
```

These give the internal import graph (A → B means A imports B):

```text
main.py            → users.py
users.py           → auth.py
payments.py        → auth.py
admin.py           → auth.py
tests/test_auth.py     → auth.py
tests/test_users.py    → users.py
tests/test_payments.py → payments.py
notifications.py   (no internal imports)
```

### The pull request

A developer opens a pull request that modifies `src/auth.py` (80 lines added, 40 removed). Nothing else changes.

PRScope walks the graph backwards from `auth.py`:

- **Directly affected:** `users.py`, `payments.py`, `admin.py`. Each imports `auth`.
- **Transitively affected:** `main.py`, through `main → users → auth`.
- **Not affected:** `notifications.py`. It has no import path to `auth`.
- **Related tests:** `test_auth.py` imports `auth`. `test_users.py` depends on `auth` through `users`. `test_payments.py` depends on `auth` through `payments`.
- **No related test found:** `admin.py`, `main.py`.

None of this proves that anything is broken. `admin.py` imports `auth`, but if it only uses a function the pull request did not touch, it is unaffected. PRScope reports that `admin.py` *might* be affected and explains why, so the reviewer can decide whether to look.

### Sample report

The comment PRScope posts, using the scoring defaults from Feature 5:

```markdown
<!-- PRSCOPE_REPORT -->
## PRScope Impact Report

> PRScope reports **potential** impact found by static import analysis.
> A dependency on a changed file does not mean the dependent is broken.

**Summary:** 1 Python file changed · 3 directly affected · 1 transitively affected · 3 related test files · Risk **MEDIUM (43/100)**

### Changed files

| File | Status | Lines |
|---|---|---|
| <code>src/auth.py</code> | modified | +80 / −40 |

### Directly affected (3)

| Module | Reason |
|---|---|
| <code>src/admin.py</code> | imports <code>auth</code> |
| <code>src/payments.py</code> | imports <code>auth</code> |
| <code>src/users.py</code> | imports <code>auth</code> |

### Transitively affected (1)

| Module | Shortest import path |
|---|---|
| <code>src/main.py</code> | main → users → auth |

### Test impact

| Test file | Relation |
|---|---|
| <code>tests/test_auth.py</code> | imports changed module <code>auth</code>; file name matches <code>auth.py</code> |
| <code>tests/test_payments.py</code> | depends on <code>auth</code> via <code>payments</code> |
| <code>tests/test_users.py</code> | depends on <code>auth</code> via <code>users</code> |

No related test file was found for: <code>src/admin.py</code>, <code>src/main.py</code>.
Related means connected by imports or naming. It does not mean these tests exercise the changed code.

### Risk assessment: MEDIUM (43/100)

| Factor | Value | Points |
|---|---|---|
| Direct dependents | 3 | 24 |
| Transitive dependents | 1 | 3 |
| Changed or affected modules without related tests | 2 | 10 |
| Deleted or renamed Python files | 0 | 0 |
| Python lines changed | 120 | 6 |
| Package `__init__.py` changed | no | 0 |

The score measures potential change impact. It is not the probability of a bug.

### Limitations

- Static analysis only. No code was executed.
- Dynamic imports, plugins and framework registration are not traced.

<sub>PRScope 0.1.0 · base 1a2b3c4 · head 5d6e7f8</sub>
```

---

## 3. Target Users

- **Pull-request reviewers** who want to see, before approving, which other modules sit downstream of the change.
- **Pull-request authors** who want to check the reach of their change and which tests are related to it before asking for review.
- **Maintainers of small and mid-sized Python repositories**, including open-source projects, who want impact context without paying for a service or running infrastructure.
- **Teams with growing Python codebases** where nobody holds the whole import structure in their head any more.

**Python first.** The MVP supports only Python source files (`.py`). Python's standard-library `ast` module makes reliable import extraction possible with no dependencies.

**Other languages later.** Multi-language support is a future extension (Section 13). It is not part of the MVP, and the MVP architecture does not need to be generalised for it in advance.

---

## 4. Product Workflow

All ten steps run inside one GitHub Actions job on the repository's runner. There is no separate backend, queue, database or hosted service.

1. **Pull-request event.** A pull request is opened, synchronized (new commits pushed) or reopened. The `pull_request` event triggers the PRScope workflow.
2. **Checkout.** The job checks out the pull request's head commit with full history (`fetch-depth: 0`) so that the base commit is available locally.
3. **Install.** The job sets up Python 3.11+ and installs PRScope from a pinned source (PyPI if published, otherwise the PRScope Git repository at a fixed commit).
4. **Read context.** PRScope reads the base SHA, head SHA, pull-request number and repository name from environment variables set by the workflow. It validates the SHAs and loads configuration from the base commit.
5. **Detect changes.** PRScope runs `git diff` between the merge base and the head to list added, modified, deleted and renamed files, with line counts. It keeps the `.py` files.
6. **Parse.** PRScope parses every Python file in the head checkout with `ast.parse` and extracts import statements. Files that fail to parse are recorded and skipped. The analysis continues.
7. **Resolve and build the graph.** Imports are resolved to repository files where possible and classified as internal, standard library or external. Internal imports become edges in a directed graph.
8. **Find impact.** PRScope traverses the graph in reverse from the changed files to find direct and transitive dependents, then identifies related test files.
9. **Score and render.** PRScope computes the risk score and renders one Markdown report that starts with the marker `<!-- PRSCOPE_REPORT -->`.
10. **Publish.** PRScope lists the pull request's comments through the GitHub API. If its marked comment exists, PRScope updates it in place. Otherwise it creates the comment. If the token cannot write comments (for example on a pull request from a fork), PRScope writes the report to the job summary and logs a warning instead.

---

## 5. MVP Features

### Feature 1: Pull Request Change Detection

**Goal:** Produce an exact list of the files changed by the pull request, with their status and line counts.

**Inputs:** `base_sha` and `head_sha` from the event, plus the local Git repository at `head_sha`.

**Method:**

```bash
git diff --name-status -M --no-color -z <base_sha>...<head_sha> --
git diff --numstat     -M --no-color -z <base_sha>...<head_sha> --
```

- The three-dot form diffs from the merge base to the head, so the list matches what GitHub shows as the pull request's changes. It does not include commits that reached the base branch after the branch point.
- `-z` produces NUL-separated output, so file names containing spaces, tabs or newlines are parsed correctly.
- `-M` enables rename detection with Git's default similarity threshold (50%).
- Git is invoked through `subprocess.run([...], shell=False)` with an argument list (Section 10).

**Statuses handled:**

| Git status | PRScope status | Notes |
|---|---|---|
| `A` | added | |
| `M` | modified | |
| `D` | deleted | File no longer exists at head. See Section 9. |
| `R<score>` | renamed | Old and new path both recorded. Treated as a deletion of the old path plus an addition of the new path for graph purposes. |
| `C<score>` | added | Copy. The new path is treated as added. |
| `T` | modified | Type change, for example a file becoming a symlink. |
| other | ignored | Logged at debug level. |

**Python filter:** A change is a Python change if its path, or for a rename either path, ends in `.py`. A rename from `x.txt` to `x.py` counts as an added Python file. A rename from `x.py` to `x.txt` counts as a deleted Python file. Files matched by the `exclude` configuration are dropped.

**Line counts:** taken from `--numstat`. Binary files report `-` and count as 0 lines.

**Pull requests with no Python changes:** PRScope still publishes or updates its comment, so a report from an earlier push is never left stale. The report says "No Python files changed in this pull request; no impact analysis was performed", lists the number of non-Python files changed, and omits the affected, test-impact and risk sections.

**Output (internal model):**

```python
@dataclass(frozen=True)
class ChangedFile:
    path: str                 # repo-relative POSIX path at head (old path for deletions)
    status: Literal["added", "modified", "deleted", "renamed"]
    old_path: str | None      # set only for renames
    lines_added: int
    lines_removed: int
```

**Testable behaviour:** For a fixture repository with scripted commits, the list of `ChangedFile` objects equals the expected list exactly, sorted by `path`.

### Feature 2: Python Dependency Graph Construction

**Goal:** Build a directed graph of internal imports for the whole repository at the head commit.

**Parsing with `ast`, not regular expressions.** Each `.py` file is read as bytes, decoded according to PEP 263 (`tokenize.open` semantics, falling back to UTF-8), and parsed with `ast.parse(source, filename=path)`. `ast.parse` compiles the source to a syntax tree only. It does not execute it. Regular expressions are not used because they misread imports inside strings, comments, docstrings and multi-line statements, and they miss imports nested in functions or `try` blocks.

PRScope walks the whole tree with `ast.walk` and collects every `ast.Import` and `ast.ImportFrom` node, including those inside functions, classes, `if`, `try` and `if TYPE_CHECKING:` blocks. Conditional imports are treated as unconditional. This over-approximates, and the report's limitations section says so.

**Import forms that must be handled:**

```python
import os                                          # stdlib
import requests                                    # external
import auth                                        # absolute, top-level module
import app.services.payment                        # absolute, dotted
import app.services.payment as pay                 # alias is irrelevant to resolution
from app.models import User                        # absolute from-import of a name
from app.services import payment                   # absolute from-import of a submodule
from .database import get_connection               # relative, level 1
from ..services.payment import process_payment     # relative, level 2
from . import utils                                # relative, submodule of current package
from .. import config                              # relative, level 2, submodule or name
from app.models import *                           # star import
```

**Resolving the two relative examples.** For a file at `src/app/api/users.py` with source root `src`, the module is `app.api.users` and its package is `app.api`:

- `from .database import get_connection` → level 1 → base package `app.api` → target `app.api.database` → `src/app/api/database.py` if it exists, else `src/app/api/database/__init__.py`.
- `from ..services.payment import process_payment` → level 2 → base package `app` → target `app.services.payment` → `src/app/services/payment.py` or `src/app/services/payment/__init__.py`.

If the file is `__init__.py`, its package is the module itself (`src/app/api/__init__.py` has package `app.api`). The full resolution algorithm is in Section 9.

**Graph definition:**

- **Nodes:** repository files, identified by repo-relative POSIX path (for example `src/auth.py`). Paths are used instead of module names because they are unique even when a monorepo has two modules with the same dotted name.
- **Edges:** `A → B` means **A imports B**. Edges exist only for internal imports.
- **Node metadata:** dotted module name(s), whether the file is a test file, whether it is an `__init__.py`, parse status.

**Classification of each import:**

| Class | Rule | In graph? |
|---|---|---|
| Internal | Resolves to a `.py` file in the repository's module index (Section 9). | Yes |
| Standard library | Not internal, and the top-level name is in `sys.stdlib_module_names`. | No |
| External | Neither of the above. Third-party packages and anything unresolvable. | No |
| Unresolved internal | Relative import, or absolute import whose top-level name matches an internal package, that resolves to no file. | No edge; recorded and reported as a limitation. |

Internal resolution is checked first, so a repository file named `logging.py` under a source root is treated as internal when imported as `logging`. This mirrors the common case where the source root is first on `sys.path`. It is documented as an assumption.

Only internal imports count towards impact.

**Exclusions:** files under `.git`, `.venv`, `venv`, `env`, `.tox`, `.nox`, `build`, `dist`, `node_modules`, `__pycache__`, `*.egg-info`, and anything matched by the configured `exclude` globs. Symlinks are not followed. Files larger than `max_file_bytes` (default 1 MB) are skipped and listed as skipped.

**Testable behaviour:** For each fixture repository, the set of edges equals an expected edge list checked into the test suite.

### Feature 3: Blast-Radius Detection

**Goal:** Given the changed Python files, find every file that depends on them directly or transitively.

**Worked example:**

```text
main.py     → users.py
users.py    → auth.py
payments.py → auth.py
admin.py    → auth.py
```

If `auth.py` changes:

- **Direct dependents:** `users.py`, `payments.py`, `admin.py`
- **Transitive dependent:** `main.py`

**Algorithm:**

1. Build the reverse adjacency map: for every edge `A → B`, record `B ← A`.
2. Seed a breadth-first search with every changed Python file at distance 0. Deleted files and the old paths of renamed files are included as ghost nodes (Section 9).
3. Pop a node and visit each importer not yet in the `visited` set. Record its distance as the current distance plus one, and record the node it was reached from (its predecessor).
4. The `visited` set makes the search terminate on cycles. Each node is enqueued at most once. Complexity is O(V + E).
5. Remove all changed files from the result. A changed file is never reported as affected, even if it imports another changed file.
6. **Direct** = distance 1. **Transitive** = distance ≥ 2.

**Several changed files:** a single multi-source BFS gives the union of the individual blast radii. Each affected file gets its minimum distance to any changed file. A file that is direct for one changed file and transitive for another is reported as direct.

**Explanations:** for each affected file the report gives one shortest import path, reconstructed from predecessors (for example `main → users → auth`). When several shortest paths exist, ties are broken by sorting on path, so output is deterministic.

**Test files** are ordinary nodes in the graph and are found by the same traversal. The report lists them under test impact (Feature 4), not under affected modules.

**Ordering:** all output lists are sorted by distance, then by path.

**Testable behaviour:** for the worked example, `direct == ["src/admin.py", "src/payments.py", "src/users.py"]` and `transitive == ["src/main.py"]`, and `src/auth.py` appears in neither.

### Feature 4: Test Impact Detection

**Goal:** List test files that are related to the change, and say how each one is related.

**Which files are test files:** a `.py` file is a test file if its name matches `test_*.py` or `*_test.py`, or any of its parent directories is named `tests` or `test`. The patterns are configurable through `test_patterns`. `conftest.py` is a test-support file (see below).

**Heuristic 1, imports (stronger evidence):** a test file found by the reverse traversal (Feature 3) is related.

- Distance 1 from a changed file: "imports changed module `X`".
- Distance ≥ 2: "depends on `X` via `Y`", where `Y` is the next node on its shortest path.

**Heuristic 2, naming convention (weaker evidence):** a test file is related to a changed or affected module `src/.../name.py` if its file name is `test_name.py` or `name_test.py`. The relation is shown as "file name matches `name.py`". If a test file matches by name only, with no import relationship, the report marks it "name match only".

**`conftest.py`:** if a `conftest.py` file changes, the report notes that it "may affect tests under `<directory>`". It does not list those tests individually, because fixture usage cannot be established from imports.

**Untested modules:** changed and affected non-test modules with no related test file under either heuristic are listed as "No related test file was found for: …". This list feeds the risk score.

**What PRScope must never claim:** that a test *covers*, *exercises* or *verifies* the changed behaviour. Import and naming relationships do not establish that. The report uses the word "related" and includes the sentence: "Related means connected by imports or naming. It does not mean these tests exercise the changed code." PRScope does not run tests, read coverage data or trace execution.

**Testable behaviour:** for the Section 2 scenario the related tests are exactly `tests/test_auth.py` (import and name), `tests/test_payments.py` (via `payments`) and `tests/test_users.py` (via `users`), and the untested list is exactly `src/admin.py` and `src/main.py`.

### Feature 5: Risk Scoring

**Goal:** A single 0–100 number with a level, computed deterministically from documented factors. The report shows each factor's contribution.

**Principles:**

- **Deterministic:** the same repository state, diff and configuration always give the same score. No randomness, no timestamps, no network data.
- **Explainable:** score = sum of factor points, clamped to 0–100. Every factor appears in the report with its raw value and points, including factors that contributed 0.
- **Configurable:** points per unit and caps are read from `[tool.prscope.risk]` in the base commit's configuration. Level thresholds are fixed.
- **Honest:** the score measures **potential change impact**. It is **not the probability of a bug**. The report says so.

**Default factors:**

| Factor key | Raw value | Points per unit | Cap |
|---|---|---|---|
| `direct_dependents` | number of directly affected non-test files | 8 | 30 |
| `transitive_dependents` | number of transitively affected non-test files | 3 | 15 |
| `untested_modules` | changed or affected non-test modules with no related test | 5 | 15 |
| `deleted_or_renamed` | Python files deleted or renamed | 10 | 20 |
| `lines_changed` | Python lines added + removed | 1 per 20 lines (floor) | 10 |
| `package_init_changed` | 1 if any changed file is an `__init__.py`, else 0 | 10 | 10 |

The default caps add up to 100.

```python
def factor_points(raw: int, per_unit: int, cap: int, unit_size: int = 1) -> int:
    return min(cap, (raw // unit_size) * per_unit)

score = max(0, min(100, sum(factor_points(...) for each factor)))
```

**Levels:**

| Score | Level |
|---|---|
| 0–29 | LOW |
| 30–59 | MEDIUM |
| 60–100 | HIGH |

**Illustrative example (the Section 2 pull request):**

| Factor | Raw | Points |
|---|---|---|
| direct_dependents | 3 | min(30, 3×8) = 24 |
| transitive_dependents | 1 | min(15, 1×3) = 3 |
| untested_modules | 2 (`admin.py`, `main.py`) | min(15, 2×5) = 10 |
| deleted_or_renamed | 0 | 0 |
| lines_changed | 120 | min(10, 6×1) = 6 |
| package_init_changed | 0 | 0 |
| **Total** | | **43 → MEDIUM** |

The weights are a reasonable starting point. They have not been calibrated against real defect data, and the documentation must say so.

**Configuration validation:** integers ≥ 0 only. Invalid values are ignored with a warning, and the default is used.

### Feature 6: Pull Request Report

**Goal:** A concise Markdown comment that a reviewer can read in under a minute.

**Sections, in order:**

1. **Marker** `<!-- PRSCOPE_REPORT -->` as the first line (invisible when rendered).
2. **Title and disclaimer:** "PRScope reports potential impact found by static import analysis. A dependency on a changed file does not mean the dependent is broken."
3. **Summary:** one line with counts of changed Python files, directly affected, transitively affected and related tests, plus the risk level and score.
4. **Changed files:** path, status (renames shown as `old → new`), lines added/removed.
5. **Directly affected:** path and reason (which changed module it imports).
6. **Transitively affected:** path and shortest import path.
7. **Test impact:** related tests with relation, the untested list, and the "related ≠ exercises" sentence.
8. **Risk assessment:** level, score, factor table, and the "not a probability of a bug" sentence.
9. **Limitations:** always present. Always includes "Static analysis only. No code was executed." and "Dynamic imports, plugins and framework registration are not traced." It also lists, when relevant: files that failed to parse, skipped files, unresolved internal imports, dynamic import calls detected (Section 9), and ambiguous module resolutions.
10. **Footer:** PRScope version, short base SHA, short head SHA.

**Large results:** any list longer than `max_items_inline` (default 10) shows the first 10 rows, and the full list goes in a collapsed block:

```markdown
<details>
<summary>Show all 47 transitively affected modules</summary>

| Module | Shortest import path |
|---|---|
| ... | ... |

</details>
```

**Size limit:** GitHub rejects comment bodies longer than 65,536 characters. If the rendered report exceeds 60,000 characters, PRScope truncates the longest `<details>` lists and appends "List truncated: N more entries not shown." The marker, summary, risk assessment and limitations are never truncated.

**No affected modules:** the report is still valid. The affected sections read "None found." and the test-impact section lists any related tests by naming only.

**Escaping:** every string that comes from the repository (paths, module names, parse error messages) is rendered through one function that HTML-escapes it and wraps it in `<code>…</code>`, with `|` escaped as `&#124;`. This keeps table cells intact, stops Markdown or HTML injection through crafted file names, and stops `@name` in a file name from notifying anyone.

**Determinism:** identical inputs give a byte-identical report. Tests compare against golden files.

---

## 6. Architecture

### Pipeline

```text
 GitHub event (pull_request)
          │
          ▼
 ┌──────────────────┐   base/head SHA, PR number, repo
 │ github.context   │──────────────────────────────┐
 └──────────────────┘                              │
          │                                        │
          ▼                                        │
 ┌──────────────────┐   list[ChangedFile]          │
 │ git.changes      │──────────────┐               │
 └──────────────────┘              │               │
          │                        │               │
          ▼                        │               │
 ┌──────────────────┐              │               │
 │ analysis.parser  │ imports per file             │
 └──────────────────┘              │               │
          ▼                        │               │
 ┌──────────────────┐              │               │
 │ analysis.resolver│ internal / stdlib / external │
 │ + module_index   │              │               │
 └──────────────────┘              │               │
          ▼                        │               │
 ┌──────────────────┐              │               │
 │ analysis.graph   │ forward + reverse adjacency  │
 └──────────────────┘              │               │
          ▼                        ▼               │
 ┌──────────────────────────────────────┐          │
 │ analysis.blast_radius / test_impact  │          │
 └──────────────────────────────────────┘          │
          ▼                                        │
 ┌──────────────────┐                              │
 │ analysis.risk    │                              │
 └──────────────────┘                              │
          ▼                                        │
 ┌──────────────────┐                              │
 │ reporting.markdown│ report string               │
 └──────────────────┘                              │
          ▼                                        ▼
 ┌──────────────────────────────────────────────────┐
 │ github.comments  (find marker → update / create) │
 └──────────────────────────────────────────────────┘
```

Each stage is a pure function of its inputs except the two edges: Git (subprocess) and the GitHub API (HTTP). Those two are isolated behind small interfaces so the analysis can be tested without network access or a real pull request.

### Suggested stack

| Concern | Choice | Notes |
|---|---|---|
| Language | Python 3.11+ | `tomllib`, `sys.stdlib_module_names` and modern typing are available. |
| Parsing | `ast` (stdlib) | Never `exec`, `eval`, `importlib` or `import` of repository code. |
| Graph | `dict[str, set[str]]` forward and reverse adjacency (stdlib) | No graph library is needed for BFS on graphs of this size. |
| Git | `git` CLI via `subprocess.run` with argument lists | Already on every GitHub-hosted runner. |
| Configuration | `tomllib` (stdlib) reading `pyproject.toml` | |
| GitHub API | `urllib.request` + `json` (stdlib) | REST API v3. No `requests` dependency. |
| CLI | `argparse` (stdlib) | |
| Runtime | GitHub Actions | |
| Tests | `pytest` (dev dependency only) | |

The analysis supports whatever syntax the Python version running PRScope supports. Repositories that use newer syntax (for example Python 3.12 `type` statements) need PRScope to run on that version or newer. Otherwise those files appear as parse failures in the limitations section.

### CLI contract

```text
prscope analyze --base <sha> --head <sha>
                [--repo-root PATH]     # default: current directory
                [--output FILE]        # write report Markdown to FILE
                [--publish]            # post/update the PR comment
                [--verbose]
```

- Without `--publish`, the report is written to stdout (or `--output`). This allows local runs and tests.
- With `--publish`, `GITHUB_TOKEN`, `GITHUB_REPOSITORY`, `PRSCOPE_PR_NUMBER` and optionally `GITHUB_API_URL` must be set.
- Exit codes: `0` analysis completed (whatever the risk level, and also when publishing was impossible because of token permissions); `1` unexpected internal error; `2` invalid usage or invalid SHA.

### Configuration

Read from `pyproject.toml` **at the base commit** (`git show <base_sha>:pyproject.toml`), so a pull request cannot change how it is scored. If the file or section is absent, defaults apply.

```toml
[tool.prscope]
source_roots = ["src"]            # default: ["src"] if src/ exists, else ["."]
exclude = ["migrations/**"]
test_patterns = ["test_*.py", "*_test.py", "tests/**", "test/**"]
max_items_inline = 10
max_file_bytes = 1_000_000

[tool.prscope.risk]
direct_dependents = { per_unit = 8, cap = 30 }
transitive_dependents = { per_unit = 3, cap = 15 }
untested_modules = { per_unit = 5, cap = 15 }
deleted_or_renamed = { per_unit = 10, cap = 20 }
lines_changed = { per_unit = 1, cap = 10, unit_size = 20 }
package_init_changed = { per_unit = 10, cap = 10 }
```

---

## 7. GitHub Actions Integration

### Illustrative workflow

`.github/workflows/prscope.yml` in the repository being analysed:

```yaml
name: PRScope

on:
  pull_request:
    types: [opened, synchronize, reopened]

permissions:
  contents: read
  pull-requests: write

concurrency:
  group: prscope-${{ github.event.pull_request.number }}
  cancel-in-progress: true

jobs:
  impact:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - name: Check out pull request head
        uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}
          fetch-depth: 0
          persist-credentials: false

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install PRScope
        # Until PRScope is on PyPI, install from its repository at a pinned commit.
        run: python -m pip install "prscope @ git+https://github.com/<owner>/prscope@<full-commit-sha>"

      - name: Run PRScope
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
          PRSCOPE_BASE_SHA: ${{ github.event.pull_request.base.sha }}
          PRSCOPE_HEAD_SHA: ${{ github.event.pull_request.head.sha }}
          PRSCOPE_PR_NUMBER: ${{ github.event.pull_request.number }}
        run: prscope analyze --base "$PRSCOPE_BASE_SHA" --head "$PRSCOPE_HEAD_SHA" --publish
```

Once PRScope is published to PyPI, the install step becomes `python -m pip install "prscope==<version>"`.

Notes on the workflow:

- **Triggers:** `opened`, `synchronize` and `reopened` cover the first run, every new push, and reopening.
- **Permissions:** `contents: read` to check out and diff, and `pull-requests: write` to create and edit the comment. Nothing else.
- **`persist-credentials: false`:** the checkout token is not left in `.git/config`. PRScope never needs to push.
- **Event values go through `env:`**, never interpolated as `${{ … }}` directly into `run:` scripts. This prevents script injection (Section 10).
- **`concurrency`** cancels an older run when a newer push arrives, so an older run cannot overwrite a newer report.
- **PRScope is installed from a pinned source**, never from the pull request's own code.

### One comment, updated in place

The stable marker is:

```text
<!-- PRSCOPE_REPORT -->
```

Publishing algorithm:

1. `GET /repos/{owner}/{repo}/issues/{number}/comments?per_page=100`, following pagination until all comments are fetched.
2. Candidate comments are those whose body **starts with** `<!-- PRSCOPE_REPORT -->` **and** whose author login is `github-actions[bot]` (configurable as `comment_author` for repositories that use a different token identity). The author check stops a human or another bot from pasting the marker to hijack the report.
3. If there are no candidates: `POST /repos/{owner}/{repo}/issues/{number}/comments` with the report.
4. If there is at least one candidate: `PATCH /repos/{owner}/{repo}/issues/comments/{id}` on the **oldest** one. If there are extra candidates, PRScope logs a warning and leaves them unchanged.
5. Request headers: `Authorization: Bearer <token>`, `Accept: application/vnd.github+json`, `X-GitHub-Api-Version: 2022-11-28`. The API base URL comes from `GITHUB_API_URL` (default `https://api.github.com`).
6. Retries: up to 2 retries with backoff on HTTP 5xx and connection errors. No retry on 4xx.
7. On HTTP 403 or 404 when writing (typically a read-only token on a fork pull request), PRScope appends the report to `$GITHUB_STEP_SUMMARY` if set, logs a warning, and exits 0.

Result: one PRScope comment per pull request, edited on every push and never duplicated.

---

## 8. Repository Structure

Proposed layout for the PRScope project itself:

```text
prscope/
├── pyproject.toml                 # packaging (hatchling or setuptools), console script `prscope`
├── README.md                      # what it does, limitations, workflow example, configuration
├── LICENSE                        # e.g. MIT or Apache-2.0
├── CHANGELOG.md
├── SECURITY.md                    # threat model summary and how to report issues
├── src/
│   └── prscope/
│       ├── __init__.py            # __version__
│       ├── __main__.py            # python -m prscope
│       ├── cli.py                 # argparse, orchestration, exit codes
│       ├── config.py              # load + validate [tool.prscope] from base commit
│       ├── models.py              # dataclasses: ChangedFile, ImportRecord, AnalysisResult, ...
│       ├── git/
│       │   ├── __init__.py
│       │   └── changes.py         # SHA validation, git diff parsing, git show
│       ├── analysis/
│       │   ├── __init__.py
│       │   ├── discovery.py       # find .py files, exclusions, size limits
│       │   ├── parser.py          # ast parsing, import extraction, dynamic-import detection
│       │   ├── module_index.py    # path ↔ dotted module name for each source root
│       │   ├── resolver.py        # absolute/relative resolution, classification
│       │   ├── graph.py           # forward/reverse adjacency, ghost nodes
│       │   ├── blast_radius.py    # multi-source reverse BFS, shortest paths
│       │   ├── test_impact.py     # test-file detection and relation heuristics
│       │   └── risk.py            # factors, points, levels
│       ├── reporting/
│       │   ├── __init__.py
│       │   ├── escape.py          # the single escaping function for repo-derived text
│       │   └── markdown.py        # report rendering, <details>, truncation
│       └── github/
│           ├── __init__.py
│           ├── context.py         # read env vars, validate inputs
│           ├── api.py             # minimal urllib REST client, retries, pagination
│           └── comments.py        # marker lookup, create/update, step-summary fallback
├── tests/
│   ├── conftest.py
│   ├── fixtures/
│   │   └── repos/                 # one directory per fixture repository (Section 11)
│   ├── unit/                      # parser, resolver, graph, blast radius, risk, escaping
│   ├── integration/               # end-to-end on fixture git repos, golden reports
│   └── golden/                    # expected report Markdown files
├── examples/
│   ├── workflows/prscope.yml      # the Section 7 workflow
│   └── sample-report.md           # the Section 2 report
└── .github/
    └── workflows/
        └── ci.yml                 # PRScope's own tests on push and pull_request
```

The subpackages `prscope.git` and `prscope.github` do not clash with third-party packages of the same name, because PRScope uses absolute imports within its own namespace. If the team prefers clearer names, `vcs` and `gh` are acceptable alternatives. The layout may change with a short written justification in the README or a design note, for example merging `module_index.py` into `resolver.py` if they turn out to be tightly coupled.

---

## 9. Important Technical Challenges

### Python Import Resolution

**Module index.** For each source root `R` (configured, plus the repository root `.` as the lowest-priority fallback), every `.py` file under `R` gets a dotted module name:

- `R/a/b/c.py` → `a.b.c`
- `R/a/b/__init__.py` → `a.b`

A file can have names under more than one root (`src/auth.py` is `auth` under `src` and `src.auth` under `.`). The index maps dotted name → list of `(root_priority, path)`.

A file's **own module name and package** come from the most specific (longest) root that contains it.

**Absolute imports** (`import a.b.c`, `from a.b import x`):

1. `import a.b.c` adds an edge to the file for `a.b.c`. It also adds edges to `a/__init__.py` and `a/b/__init__.py` if they exist, because importing a submodule runs its parent packages' `__init__`.
2. `from a.b import x`: if `a.b.x` is in the index, the edge goes to `a.b.x` (submodule), plus `a.b`'s `__init__.py` if it exists. Otherwise the edge goes to `a.b` (`x` is a name defined in `a.b`).
3. `from a.b import *` adds an edge to `a.b` only. PRScope does not expand `__all__`.
4. Lookup order: index first (internal). If not found and the top-level name is in `sys.stdlib_module_names`, the import is stdlib. If not found but the top-level name `a` exists in the index as an internal package, the import is **unresolved internal**. Otherwise it is external.

**Relative imports** (`from .x import y`, level `n`):

1. Start from the importing file's package (for `__init__.py`, the package is the module itself).
2. Remove `n − 1` trailing components. If that removes more components than exist, the import is unresolved, and the report notes "relative import beyond top-level package".
3. Append the `from` part (if any), then apply rules 1–2 of the absolute case.

**Ambiguity.** If a dotted name maps to several files (for example two monorepo roots each defining `utils`), PRScope prefers the file under the same root as the importing file. If none is under the same root, it adds edges to **all** candidates and lists the ambiguity under limitations. Over-reporting is preferred to silently missing a dependent.

**Known limits stated in the report:** `sys.path` manipulation, `.pth` files, editable installs that map names to other directories, and `PYTHONPATH` set by test runners are not modelled. Source roots must be configured to match how the code is actually imported.

### Dependency Cycles

Python allows import cycles (`a → b → a`), and real repositories have them. The reverse BFS keeps a `visited` set and enqueues each node at most once, so it always terminates in O(V + E). In a cycle that contains a changed file, the other members of the cycle are reported as affected, and the changed file itself is still excluded. Shortest-path explanations never contain a repeated node. Cycles are not errors and are not reported as problems. Reporting cycles is not an MVP feature.

### Renamed and Deleted Files

The graph is built from the head checkout, where deleted files and old paths of renamed files no longer exist. Files that still import them would otherwise lose those edges and disappear from the blast radius, which is exactly when they matter most.

**Ghost nodes:** for every deleted Python file and every old path of a renamed Python file, PRScope adds a ghost node to the module index with the module name(s) the old path had. It does this using the base commit's paths. No file content is needed. During resolution, an import that matches a ghost name produces an edge to the ghost node, and the report marks it "imports deleted module `X`" or "imports renamed module `X` (now `Y`)".

- **Deleted module:** dependents are found through ghost edges. They are likely to fail at import time, but PRScope still reports them as *potentially* affected, because the import could be guarded by `try/except ImportError` or be dead code.
- **Renamed module:** the new path is a changed node (added) and the old path is a ghost node. The blast radius is the union of both. Importers that were updated in the same pull request now point at the new path. Importers still using the old name point at the ghost.
- **Limit:** files that stopped importing a module in this pull request are not listed, because the graph reflects the head state. This is documented.

### Monorepos

- Multiple `source_roots` let one repository contain several packages, for example `services/api/src` and `services/worker/src`.
- If roots are not configured, PRScope uses `src` if it exists, otherwise the repository root. In a monorepo the auto-detection will often be wrong, and the README must say that monorepos need explicit `source_roots`.
- Name collisions across roots are handled by the ambiguity rule above.
- Performance target: a repository with 5,000 Python files completes analysis (excluding `pip install`) in under 60 seconds on a standard GitHub-hosted Ubuntu runner. Parsing dominates. If needed, files can be parsed in a `concurrent.futures.ProcessPoolExecutor`, with results sorted afterwards to keep output deterministic.
- Per-project reports and per-project scoring are not MVP features.

### Dynamic Imports

Static analysis cannot resolve imports whose target is computed at runtime. Examples:

```python
importlib.import_module(f"plugins.{name}")
__import__(module_name)
getattr(importlib, "import_module")("x")
entry_points(group="myapp.plugins")
```

MVP behaviour:

- **Detection only:** the parser flags calls to `importlib.import_module` and `__import__` (matched by name in the AST), and lists the files that contain them under limitations as "dynamic import detected; targets not resolved".
- **No resolution,** not even for string literals. Resolving literal arguments is a possible later improvement, but it is not in the MVP.
- Plugins, entry points, Django `INSTALLED_APPS`, string references in configuration files, and framework registration are not detected. The limitations section says so in every report.

---

## 10. Security Requirements

Pull-request content is **untrusted input**. A pull request, especially from a fork, can contain any file names, any file contents and any configuration. Every requirement below is mandatory for the MVP and is checked in the security review in milestone 8.

1. **Never execute or import repository code.** No `exec`, `eval`, `import`, `importlib`, `runpy`, `compile` in exec mode, or `pickle` on repository content. Never run `setup.py`, `pip install .`, `pytest`, `tox` or any script from the repository. `ast.parse` is the only consumer of Python source.
2. **Never expose tokens.** `GITHUB_TOKEN` is read from the environment, sent only in the `Authorization` header to `GITHUB_API_URL`, and never logged, never written into the report, never put in a URL, and never passed on a command line. Exceptions are caught and logged without request headers. Checkout uses `persist-credentials: false`.
3. **Least privilege.** The workflow requests only `contents: read` and `pull-requests: write`. PRScope needs no other permission and no other secret.
4. **No privileged secrets for untrusted code.** The recommended trigger is `pull_request`. For fork pull requests, GitHub then gives a read-only token and no repository secrets. In that case PRScope cannot comment and falls back to the job summary (Section 7). The README must explain this trade-off. If a maintainer chooses `pull_request_target` to get comments on forks, the documentation must require that: PRScope is installed from a pinned source, never from the pull request; the pull-request head is only checked out as data and never built, installed or executed; and no other step in that job runs pull-request code. PRScope must not ship a `pull_request_target` workflow as its default example.
5. **No unsafe shell interpolation.** All subprocess calls use argument lists with `shell=False`. SHAs are validated against `^[0-9a-f]{40}$` (or `{64}` for SHA-256 repositories) before use. Paths are passed after `--`. In workflow files, event fields reach scripts only through `env:`, never through `${{ }}` inside `run:`.
6. **Malformed files must not crash the analysis.** Per-file failures (`SyntaxError`, `ValueError` for null bytes, `UnicodeDecodeError`, `RecursionError` on deeply nested code, `MemoryError`, `OSError`) are caught. The file is recorded as "could not be parsed" with a short, escaped reason, and the analysis continues. Oversized files are skipped. Symlinks are not followed, and any path that resolves outside the repository root is ignored.
7. **Untrusted text in output.** All repository-derived strings in the report go through the escaping function (Feature 6), so file names cannot inject Markdown, HTML, a fake marker, or `@mention` notifications.
8. **Configuration from the base commit.** `[tool.prscope]` is read from the base commit, so a pull request cannot change its own scoring or exclusions. Values are type-checked and range-checked. TOML is parsed with `tomllib`, which is data-only.
9. **Comment ownership.** PRScope edits only comments authored by the expected bot login that begin with the marker (Section 7).
10. **Resource limits.** The workflow sets `timeout-minutes`. PRScope bounds file size and comment size.

---

## 11. Testing Requirements

### Fixture repositories

Tests use small, realistic fixture repositories stored as plain directory trees under `tests/fixtures/repos/<name>/`. A pytest fixture copies each one into a temporary directory, runs `git init`, commits a **base** state, applies a scripted change, and commits a **head** state. This exercises the real `git diff` path. Each fixture has a checked-in `expected.json` (edges, changed files, direct, transitive, related tests, score) and, where useful, a golden report.

Fixtures must look like real code: packages with `__init__.py`, functions and classes, docstrings, `if __name__ == "__main__":` blocks, and imports in various positions. They must not be lists of bare import lines only.

### Required test cases

1. **One file importing another:** `b.py` imports `a.py`. Changing `a.py` reports `b.py` as directly affected.
2. **Multiple direct dependents:** three modules import `auth.py`. All three are direct, sorted by path.
3. **Multi-level chains:** `d → c → b → a`. Changing `a` gives `b` direct, `c` and `d` transitive, with correct shortest paths.
4. **Circular imports:** `a ↔ b`, and `c → a`. Changing `a` terminates, reports `b` and `c`, and excludes `a`.
5. **Relative imports:** `from .database import get_connection` and `from ..services.payment import process_payment` resolve to the correct files. A relative import beyond the top-level package is reported as unresolved and does not crash.
6. **Absolute imports:** `import a.b.c`, `from a.b import c` (submodule), `from a.b import name` (attribute) and aliases resolve correctly, including edges to parent `__init__.py`.
7. **External package imports:** `import requests`, `import numpy as np` and `import os` produce no edges and are classified external and stdlib.
8. **Missing modules:** `from app.missing import x`, where `app` is an internal package, is recorded as unresolved internal, listed under limitations, and produces no edge.
9. **Deleted modules:** deleting `auth.py` while `users.py` still imports it reports `users.py` as directly affected through a ghost node, and the `deleted_or_renamed` factor counts it.
10. **Renamed modules:** renaming `auth.py` to `authentication.py`, with one importer updated and one not, reports both importers, and status `renamed` with the old and new paths.
11. **Multiple changed files:** changing `auth.py` and `billing.py` gives the union of dependents, with minimum distances. A changed file that imports another changed file is not listed as affected.
12. **Files with syntax errors:** a file with invalid syntax, and a file containing null bytes, are listed as "could not be parsed". The rest of the analysis and the report complete normally.
13. **Packages containing `__init__.py`:** imports of a package resolve to its `__init__.py`. Changing `__init__.py` sets `package_init_changed`. Relative imports inside `__init__.py` use the package itself as the base.
14. **Namespace packages:** a directory without `__init__.py` under a source root still resolves `import ns.mod` to `ns/mod.py`.
15. **Test files importing modified modules:** `tests/test_auth.py` importing `auth` is listed as related with "imports changed module". A name-only match is labelled "name match only". The report never uses the words "covers" or "exercises" positively.
16. **Large dependency graphs:** a generated repository of 2,000 modules with layered imports and some cycles finishes analysis within a fixed time budget on CI (target under 20 seconds). Two runs produce byte-identical reports.

### Additional required tests

- **Risk algorithm in isolation:** unit tests of `risk.py` with hand-built inputs, independent of parsing and graphs. Cover each factor at zero, below cap, at cap and above cap; clamping to 0–100; level boundaries at exactly 29/30 and 59/60; custom configured weights; invalid configuration falling back to defaults; and the Section 2 example producing exactly 43 / MEDIUM.
- **Report with no affected modules:** a pull request changing a leaf module with no importers produces a valid report. All sections are present, "None found." appears where expected, and the marker is the first line.
- **No Python changes:** a pull request changing only `README.md` produces the "no Python files changed" report.
- **Escaping:** a fixture file named ``we`ird|<b>@user.py`` renders safely.
- **Publishing:** `github.comments` tested against a fake HTTP layer for create, update, pagination, ignoring marker comments from other authors, and the 403 fallback to the job summary.
- **Security regression:** a test fails if any module in `src/prscope` calls `exec`, `eval`, `importlib.import_module`, `__import__`, `runpy`, or `subprocess` with `shell=True`. Implement it with an AST scan of PRScope's own source.

CI for PRScope runs the full suite on Python 3.11 and the newest stable Python, on Ubuntu.

---

## 12. MVP Scope and Explicit Non-Goals

The MVP is Features 1–6, the GitHub Actions integration, and the tests above. The following must **not** be built:

- AI code review
- LLM-based bug detection
- Automatic code changes or suggested patches
- Test generation
- Runtime tracing, coverage collection or executing tests
- Full semantic analysis (type inference, call graphs, data flow)
- Support for every language. The MVP is Python only.
- A hosted dashboard
- User accounts
- Subscriptions or billing
- An external database
- Paid APIs

PRScope also does not block merges or set required status checks in the MVP. It only comments.

---

## 13. Future Extensions

None of the following may start before the MVP has been validated on real repositories and real pull requests.

- **Multi-language analysis:** a parser and resolver per language behind the same graph and report.
- **Framework-aware analysis:** understanding registration patterns, for example Django apps or pytest fixtures, to reduce the dynamic-import blind spot.
- **GitHub Checks:** publishing results as a check run in addition to, or instead of, a comment.
- **Historical risk:** using the repository's own Git history (for example change frequency of a file) as an extra scoring factor, computed from Git inside the job.
- **Test selection:** outputting the list of related tests in a machine-readable form so a later CI step can choose to run them.
- **Graph visualization:** rendering the affected subgraph, for example as a Mermaid diagram inside the comment.
- **Change-aware (symbol-level) analysis:** mapping changed lines to changed functions and classes, and reporting only dependents that import those symbols.
- **Configurable risk policies:** user-defined factors, per-path weights and per-path thresholds.

---

## 14. Acceptance Criteria

The MVP is accepted when all of the following are true:

- PRScope is installable in a Python repository by adding one workflow file and installing a pinned version from PyPI or from its Git repository.
- It runs automatically on `pull_request` events of type `opened`, `synchronize` and `reopened`.
- It detects added, modified, deleted and renamed `.py` files between the pull request's merge base and head, and handles pull requests with no Python changes.
- It parses internal imports, both absolute and relative, with the `ast` module, and classifies every import as internal, standard library or external.
- It builds a directed internal import graph in which `A → B` means A imports B.
- It finds direct and transitive dependents of all changed files by cycle-safe reverse traversal, excluding the changed files themselves, and matches the `auth.py` example in Feature 3 exactly.
- It finds related test files using the documented import and naming heuristics, and never claims that a test covers the changed behaviour.
- It computes a deterministic, explainable 0–100 risk score with LOW/MEDIUM/HIGH levels and configurable weights, and the report shows every factor's contribution.
- It produces a readable Markdown report with the summary, changed files, directly affected, transitively affected, test impact, risk assessment and limitations sections, using collapsed details for large lists.
- It publishes exactly one comment per pull request, identified by `<!-- PRSCOPE_REPORT -->`, and updates that comment on later runs instead of creating duplicates.
- It handles deleted files, renamed files, syntax errors, missing modules, relative imports beyond the top-level package, namespace packages and `__init__.py` packages without crashing.
- It never executes or imports repository code, as verified by code review and the automated security regression test.
- Automated tests cover change detection, parsing, resolution, graph construction, blast radius, test impact, risk scoring, report rendering and comment publishing, including all sixteen cases in Section 11.
- It works with no paid services, no LLM and no external backend or database. Its only network dependency is the GitHub API, called with the workflow's own token.

---

## 15. Development Instructions

Work in this order. Do not skip ahead to code.

### Before writing code

1. **Review this specification and name its weaknesses.** Write a short design note (in the repository, for example `docs/design.md`) that lists where this spec is weak or may be wrong. Known weak points to evaluate at minimum:
   - Module-level granularity flags every importer of a file, even if the change touches a function nobody imports. This produces false positives.
   - Treating conditional and `TYPE_CHECKING` imports as real edges over-reports.
   - Name-based test matching is noisy in repositories with generic module names such as `utils.py`.
   - The default risk weights are not calibrated against real data.
   - Source-root auto-detection will be wrong for many monorepos and some flat layouts.
   - Fork pull requests get no comment under the safe `pull_request` trigger.
   - The head-only graph misses importers that were removed in the same pull request.
   - Edges to parent `__init__.py` files may make every module look dependent on a top-level package's `__init__`.
2. **Explain import resolution.** In the design note, restate the algorithm from Section 9 in your own words, with at least the two relative-import examples worked through, and note any change you make.
3. **Propose the graph representation.** Confirm or change the path-keyed `dict[str, set[str]]` forward/reverse adjacency with ghost nodes, and justify it.
4. **Define the scoring.** Confirm or adjust the factors and defaults from Feature 5. Whatever you choose, the Section 2 example must be recomputed and documented.
5. **Explain the Actions security model.** Describe the trigger, permissions, token handling, fork behaviour and the `pull_request_target` caveats from Section 10.

### Milestones

Each milestone ends with passing tests, updated documentation for what it adds, and **no fabricated functionality**: no stubs that pretend to work, no hard-coded results, no report sections showing data that was not computed. If something is not implemented yet, the code raises `NotImplementedError` or the report omits the section.

1. **Change detection.** `git/changes.py`: SHA validation, `git diff --name-status/--numstat -M -z` parsing, all statuses, `.py` filter, exclusions. Tests use fixture Git repositories.
2. **Parsing.** `analysis/discovery.py`, `analysis/parser.py`: file discovery, encoding handling, `ast` import extraction at all nesting levels, dynamic-import detection, robust per-file error handling. Tests include syntax errors, null bytes and huge files.
3. **Resolution and graph.** `analysis/module_index.py`, `analysis/resolver.py`, `analysis/graph.py`: source roots, absolute and relative resolution, classification, ambiguity, namespace packages, `__init__.py`, ghost nodes. Tests cover required cases 1, 5–8, 13 and 14 at graph level.
4. **Blast radius.** `analysis/blast_radius.py`: multi-source reverse BFS, distances, shortest paths, deterministic ordering, changed-file exclusion. Tests cover cases 2–4, 9–11 and 16.
5. **Test impact.** `analysis/test_impact.py`: test-file detection, import and naming relations, `conftest.py` note, untested list. Tests cover case 15 and the Section 2 scenario.
6. **Risk and reporting.** `analysis/risk.py`, `reporting/`: factors, config loading from base, levels, Markdown rendering, `<details>`, truncation, escaping. Tests include the standalone risk tests, the empty-impact report, the no-Python-changes report and golden files.
7. **Actions and publishing.** `github/`, `cli.py`, `examples/workflows/prscope.yml`: environment handling, REST client, marker lookup with author check, create or update, pagination, retries, job-summary fallback. Tests use a fake HTTP layer. Then run end-to-end on a real test repository on GitHub, including a second push that updates the same comment.
8. **Edge cases, security review, docs and packaging.** Go through Section 10 point by point and record the result. Add the security regression test. Measure the performance target. Write the README (installation, configuration, limitations, fork behaviour). Finish `pyproject.toml` with a `prscope` console script, tag a release, and make the Git-install path in the example workflow work.

---

## Final Product Goal

For every Python pull request, PRScope answers three questions:

1. **What changed?**
2. **What else might be affected?**
3. **Why should a reviewer look there?**

It answers them from static analysis alone, shows its reasoning, and states what it cannot know.

Build the smallest reliable version first. A correct, deterministic, well-tested import-graph report is worth more than a broad tool that guesses.
