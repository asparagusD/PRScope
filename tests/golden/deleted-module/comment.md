<!-- PRSCOPE_REPORT -->
## PRScope impact report

> PRScope reports **potential** impact found by static import analysis.
> A dependency on a changed file does not mean the dependent is broken.

Base `41b7a0225ac926e1fa81e6bef6b9d305eb79a70c` · head `5c971fc24020e699e7ea8600b9c13540de3a9eac`
Compared from merge-base `41b7a0225ac926e1fa81e6bef6b9d305eb79a70c`

### Changed Python files (1)

- <code>src/auth.py</code> deleted

### Potential change impact: MEDIUM (37/100)

> Potential change impact summarises, from 0 to 100, how far this change reaches through the repository's import graph: how many modules import the changed code, how central the changed modules are, how many changed, whether a test imports them, and structural signals such as an import that no longer resolves. It is not the chance that the change contains a defect, it is not a judgement of code quality, and it is not advice to merge or not to merge. Its weights are uncalibrated: no defect data was used to choose them.

| Factor | Raw | Weight | Saturates at | Points | Why |
|---|---:|---:|---:|---:|---|
| Direct reach | 2 | 25 | 32 | 8 | 2 modules import a changed module directly. |
| Transitive reach | 2 | 20 | 10 | 4 | 2 of 3 source modules import a changed module directly or through other modules. |
| Hub position | 2 | 15 | 2 | 15 | <code>src/auth.py</code> is imported by 2 modules; 2 of the 2 other source modules are imported by fewer. |
| Change breadth | 1 | 10 | 16 | 2 | 1 Python source module changed. |
| Test gap | 0 | 15 | 3 | 0 | No changed source module is left at head for a test to import. |
| Structural flags | 8 | 15 | 15 | 8 | Flags: import-no-longer-resolves. |

The factors give 37. An import no longer resolves, so the score is at least 30 (medium).

### Findings (2)

- <code>src/admin.py</code> `import-no-longer-resolves`: line <code>1</code>, module <code>auth</code>, target <code>src/auth.py</code>
- <code>src/users.py</code> `import-no-longer-resolves`: line <code>1</code>, module <code>auth</code>, target <code>src/auth.py</code>

### Directly affected (2)

- <code>src/admin.py</code> · confirmed
- <code>src/users.py</code> · confirmed

### Related tests (0)

No test file is related to the change.

Related means connected by imports or naming. It does not mean these tests exercise the changed code.

No related test file was found for: <code>src/admin.py</code>, <code>src/users.py</code>.

## Limitations

- Dynamic imports are not traced.
- The pull request is compared with its merge-base, not the latest base.
- Files using syntax newer than the analysing Python are not parsed.
- Static analysis only: no code is run, imported or installed.
- Some import forms are not supported.
