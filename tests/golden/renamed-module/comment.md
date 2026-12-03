<!-- PRSCOPE_REPORT -->
## PRScope impact report

> PRScope reports **potential** impact found by static import analysis.
> A dependency on a changed file does not mean the dependent is broken.

Base `41b7a0225ac926e1fa81e6bef6b9d305eb79a70c` · head `8772e26844e6bac5f8de48750faf8bf8a54fd57f`
Compared from merge-base `41b7a0225ac926e1fa81e6bef6b9d305eb79a70c`

### Changed Python files (2)

- <code>src/authentication.py</code> renamed from <code>src/auth.py</code>
- <code>src/users.py</code> modified

### Potential change impact: MEDIUM (43/100)

> Potential change impact summarises, from 0 to 100, how far this change reaches through the repository's import graph: how many modules import the changed code, how central the changed modules are, how many changed, whether a test imports them, and structural signals such as an import that no longer resolves. It is not the chance that the change contains a defect, it is not a judgement of code quality, and it is not advice to merge or not to merge. Its weights are uncalibrated: no defect data was used to choose them.

| Factor | Raw | Weight | Saturates at | Points | Why |
|---|---:|---:|---:|---:|---|
| Direct reach | 1 | 25 | 32 | 4 | 1 module imports a changed module directly. |
| Transitive reach | 1 | 20 | 10 | 2 | 1 of 3 source modules imports a changed module directly or through other modules. |
| Hub position | 2 | 15 | 2 | 15 | <code>src/authentication.py</code> is imported by 1 module; 2 of the 2 other source modules are imported by fewer. |
| Change breadth | 2 | 10 | 16 | 4 | 2 Python source modules changed. |
| Test gap | 2 | 15 | 3 | 10 | 2 changed source modules have no test file that imports them. |
| Structural flags | 8 | 15 | 15 | 8 | Flags: import-no-longer-resolves. |

The factors give 43. An import no longer resolves, so the score is at least 30 (medium).

### Findings (1)

- <code>src/admin.py</code> `import-no-longer-resolves`: line <code>1</code>, module <code>auth</code>, target <code>src/auth.py</code>

### Directly affected (1)

- <code>src/admin.py</code> · confirmed

### Related tests (0)

No test file is related to the change.

Related means connected by imports or naming. It does not mean these tests exercise the changed code.

No test file imports these changed source modules: <code>src/authentication.py</code>, <code>src/users.py</code>.

No related test file was found for: <code>src/admin.py</code>, <code>src/authentication.py</code>, <code>src/users.py</code>.

## Limitations

- Dynamic imports are not traced.
- The pull request is compared with its merge-base, not the latest base.
- Files using syntax newer than the analysing Python are not parsed.
- Static analysis only: no code is run, imported or installed.
- Some import forms are not supported.
