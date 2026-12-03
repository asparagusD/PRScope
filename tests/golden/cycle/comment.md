<!-- PRSCOPE_REPORT -->
## PRScope impact report

> PRScope reports **potential** impact found by static import analysis.
> A dependency on a changed file does not mean the dependent is broken.

Base `6cf5f4e1700b719399f5999964ddf69eb16903db` · head `b75d78d2bc6744e6c648e7f3987d15b1bb8900ac`
Compared from merge-base `6cf5f4e1700b719399f5999964ddf69eb16903db`

### Changed Python files (1)

- <code>src/a.py</code> modified

### Potential change impact: MEDIUM (34/100)

> Potential change impact summarises, from 0 to 100, how far this change reaches through the repository's import graph: how many modules import the changed code, how central the changed modules are, how many changed, whether a test imports them, and structural signals such as an import that no longer resolves. It is not the chance that the change contains a defect, it is not a judgement of code quality, and it is not advice to merge or not to merge. Its weights are uncalibrated: no defect data was used to choose them.

| Factor | Raw | Weight | Saturates at | Points | Why |
|---|---:|---:|---:|---:|---|
| Direct reach | 2 | 25 | 32 | 8 | 2 modules import a changed module directly. |
| Transitive reach | 2 | 20 | 10 | 4 | 2 of 8 source modules import a changed module directly or through other modules. |
| Hub position | 7 | 15 | 7 | 15 | <code>src/a.py</code> is imported by 2 modules; 7 of the 7 other source modules are imported by fewer. |
| Change breadth | 1 | 10 | 16 | 2 | 1 Python source module changed. |
| Test gap | 1 | 15 | 3 | 5 | 1 changed source module has no test file that imports it. |
| Structural flags | 0 | 15 | 15 | 0 | No structural flags. |

### Directly affected (2)

- <code>src/b.py</code> · confirmed
- <code>src/c.py</code> · confirmed

### Related tests (0)

No test file is related to the change.

Related means connected by imports or naming. It does not mean these tests exercise the changed code.

No test file imports these changed source modules: <code>src/a.py</code>.

No related test file was found for: <code>src/a.py</code>, <code>src/b.py</code>, <code>src/c.py</code>.

## Limitations

- Dynamic imports are not traced.
- The pull request is compared with its merge-base, not the latest base.
- Files using syntax newer than the analysing Python are not parsed.
- Static analysis only: no code is run, imported or installed.
- Some import forms are not supported.
