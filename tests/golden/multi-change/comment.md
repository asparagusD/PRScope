<!-- PRSCOPE_REPORT -->
## PRScope impact report

> PRScope reports **potential** impact found by static import analysis.
> A dependency on a changed file does not mean the dependent is broken.

Base `b1e80f5116b7a9b948996cc65c38794c3177191c` · head `8d01c1d6257ecb0561406b6bd93f618da8de066d`
Compared from merge-base `b1e80f5116b7a9b948996cc65c38794c3177191c`

### Changed Python files (2)

- <code>src/auth.py</code> modified
- <code>src/billing.py</code> modified

### Potential change impact: MEDIUM (41/100)

> Potential change impact summarises, from 0 to 100, how far this change reaches through the repository's import graph: how many modules import the changed code, how central the changed modules are, how many changed, whether a test imports them, and structural signals such as an import that no longer resolves. It is not the chance that the change contains a defect, it is not a judgement of code quality, and it is not advice to merge or not to merge. Its weights are uncalibrated: no defect data was used to choose them.

| Factor | Raw | Weight | Saturates at | Points | Why |
|---|---:|---:|---:|---:|---|
| Direct reach | 2 | 25 | 32 | 8 | 2 modules import a changed module directly. |
| Transitive reach | 2 | 20 | 10 | 4 | 2 of 4 source modules import a changed module directly or through other modules. |
| Hub position | 3 | 15 | 3 | 15 | <code>src/auth.py</code> is imported by 2 modules; 3 of the 3 other source modules are imported by fewer. |
| Change breadth | 2 | 10 | 16 | 4 | 2 Python source modules changed. |
| Test gap | 2 | 15 | 3 | 10 | 2 changed source modules have no test file that imports them. |
| Structural flags | 0 | 15 | 15 | 0 | No structural flags. |

### Directly affected (2)

- <code>src/api.py</code> · confirmed
- <code>src/users.py</code> · confirmed

### Related tests (0)

No test file is related to the change.

Related means connected by imports or naming. It does not mean these tests exercise the changed code.

No test file imports these changed source modules: <code>src/auth.py</code>, <code>src/billing.py</code>.

No related test file was found for: <code>src/api.py</code>, <code>src/auth.py</code>, <code>src/billing.py</code>, <code>src/users.py</code>.

## Limitations

- Dynamic imports are not traced.
- The pull request is compared with its merge-base, not the latest base.
- Files using syntax newer than the analysing Python are not parsed.
- Static analysis only: no code is run, imported or installed.
- Some import forms are not supported.
