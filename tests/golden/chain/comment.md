<!-- PRSCOPE_REPORT -->
## PRScope impact report

> PRScope reports **potential** impact found by static import analysis.
> A dependency on a changed file does not mean the dependent is broken.

Base `0e0e023288308d129e7d588355312387e30ef5be` · head `d1db10de0c0b97ff7163700d59e43a9f203e4a7b`
Compared from merge-base `0e0e023288308d129e7d588355312387e30ef5be`

### Changed Python files (1)

- <code>src/auth.py</code> modified

### Potential change impact: MEDIUM (38/100)

> Potential change impact summarises, from 0 to 100, how far this change reaches through the repository's import graph: how many modules import the changed code, how central the changed modules are, how many changed, whether a test imports them, and structural signals such as an import that no longer resolves. It is not the chance that the change contains a defect, it is not a judgement of code quality, and it is not advice to merge or not to merge. Its weights are uncalibrated: no defect data was used to choose them.

| Factor | Raw | Weight | Saturates at | Points | Why |
|---|---:|---:|---:|---:|---|
| Direct reach | 3 | 25 | 32 | 8 | 3 modules import a changed module directly. |
| Transitive reach | 4 | 20 | 10 | 8 | 4 of 5 source modules import a changed module directly or through other modules. |
| Hub position | 4 | 15 | 4 | 15 | <code>src/auth.py</code> is imported by 3 modules; 4 of the 4 other source modules are imported by fewer. |
| Change breadth | 1 | 10 | 16 | 2 | 1 Python source module changed. |
| Test gap | 1 | 15 | 3 | 5 | 1 changed source module has no test file that imports it. |
| Structural flags | 0 | 15 | 15 | 0 | No structural flags. |

### Directly affected (3)

- <code>src/admin.py</code> · confirmed
- <code>src/payments.py</code> · confirmed
- <code>src/users.py</code> · confirmed

### Transitively affected (1)

- <code>src/main.py</code> · confirmed · 2 hops via <code>src/users.py</code>

### Related tests (0)

No test file is related to the change.

Related means connected by imports or naming. It does not mean these tests exercise the changed code.

No test file imports these changed source modules: <code>src/auth.py</code>.

No related test file was found for: <code>src/admin.py</code>, <code>src/auth.py</code>, <code>src/main.py</code>, <code>src/payments.py</code>, <code>src/users.py</code>.

## Limitations

- Dynamic imports are not traced.
- The pull request is compared with its merge-base, not the latest base.
- Files using syntax newer than the analysing Python are not parsed.
- Static analysis only: no code is run, imported or installed.
- Some import forms are not supported.
