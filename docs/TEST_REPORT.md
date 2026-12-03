# Test report

Status values: `pass`, `fail`, `not run`, `not verified`. Evidence is a command with its real output, a CI run link, a screenshot path or MCP evidence; never an assertion without one.

## Gates

| Gate | Chunk | Verdict | Evidence |
|---|---|---|---|
| G0 | C1.G | not run | |
| G1 | C3.G | not run | |
| G2 | C4.G | not run | |
| G3 | C5.G | not run | |
| G4 | C6.G | not run | |
| G5 | C7.G | not run | |
| G6 | C8.G | not run | |
| G7 | C12.G | not run | |
| G8 | C13.G | not run | |

## SPEC §11 test cases

| # | Case | Test file | Status |
|---|---|---|---|
| 1 | One file importing another | | not run |
| 2 | Multiple direct dependents | | not run |
| 3 | Multi-level chains | | not run |
| 4 | Circular imports | | not run |
| 5 | Relative imports | | not run |
| 6 | Absolute imports | | not run |
| 7 | External package imports | | not run |
| 8 | Missing modules | | not run |
| 9 | Deleted modules | | not run |
| 10 | Renamed modules | | not run |
| 11 | Multiple changed files | | not run |
| 12 | Files with syntax errors | | not run |
| 13 | Packages containing `__init__.py` | | not run |
| 14 | Namespace packages | | not run |
| 15 | Test files importing modified modules | | not run |
| 16 | Large dependency graphs | | not run |
| — | Risk algorithm in isolation | | not run |
| — | Report with no affected modules | | not run |

## SPEC §14 acceptance criteria

| # | Criterion | Evidence | Status |
|---|---|---|---|
| 1 | Installable in a Python repository | | not run |
| 2 | Runs automatically on pull requests | | not run |
| 3 | Detects changed Python files | | not run |
| 4 | Parses internal imports | | not run |
| 5 | Builds the graph | | not run |
| 6 | Finds direct and transitive dependents | | not run |
| 7 | Finds related tests by documented heuristics | | not run |
| 8 | Deterministic, explainable score | | not run |
| 9 | Readable Markdown report | | not run |
| 10 | Publishes or updates one comment | | not run |
| 11 | Handles deleted files and basic resolution edge cases | | not run |
| 12 | Never executes repository code | | not run |
| 13 | Automated tests cover the main analysis | | not run |
| 14 | Works without paid services or an external backend | | not run |

## Not verified

| What | Why it could not be verified | What would verify it |
|---|---|---|
| (none yet) | | |
