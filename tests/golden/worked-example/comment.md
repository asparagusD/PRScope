<!-- PRSCOPE_REPORT -->
## PRScope impact report

> PRScope reports **potential** impact found by static import analysis.
> A dependency on a changed file does not mean the dependent is broken.

Base `57e437469eafac1ad71a599725750ab699cd1871` · head `ca32d66975aba61bb746266bb0fc5529c33ad999`
Compared from merge-base `57e437469eafac1ad71a599725750ab699cd1871`

### Changed Python files (2)

- <code>src/auth.py</code> modified
- <code>src/notifications.py</code> deleted

### Potential change impact: MEDIUM (43/100)

> Potential change impact summarises, from 0 to 100, how far this change reaches through the repository's import graph: how many modules import the changed code, how central the changed modules are, how many changed, whether a test imports them, and structural signals such as an import that no longer resolves. It is not the chance that the change contains a defect, it is not a judgement of code quality, and it is not advice to merge or not to merge. Its weights are uncalibrated: no defect data was used to choose them.

| Factor | Raw | Weight | Saturates at | Points | Why |
|---|---:|---:|---:|---:|---|
| Direct reach | 3 | 25 | 32 | 8 | 3 modules import a changed module directly. |
| Transitive reach | 4 | 20 | 10 | 8 | 4 of 6 source modules import a changed module directly or through other modules. |
| Hub position | 5 | 15 | 5 | 15 | <code>src/auth.py</code> is imported by 3 modules; 5 of the 5 other source modules are imported by fewer. |
| Change breadth | 2 | 10 | 16 | 4 | 2 Python source modules changed. |
| Test gap | 0 | 15 | 3 | 0 | Every changed source module has a test file that imports it. |
| Structural flags | 8 | 15 | 15 | 8 | Flags: import-no-longer-resolves. |

The factors give 43. An import no longer resolves, so the score is at least 30 (medium).

### Findings (1)

- <code>src/admin.py</code> `import-no-longer-resolves`: line <code>2</code>, module <code>notifications</code>, target <code>src/notifications.py</code>

### Directly affected (3)

- <code>src/admin.py</code> · confirmed
- <code>src/payments.py</code> · confirmed
- <code>src/users.py</code> · confirmed

### Transitively affected (1)

- <code>src/main.py</code> · confirmed · 2 hops via <code>src/users.py</code>

### Related tests (3)

- <code>tests/test&#95;auth.py</code> · imports <code>src/auth.py</code> · confirmed
- <code>tests/test&#95;payments.py</code> · depends on <code>src/auth.py</code> via <code>src/payments.py</code> · confirmed
- <code>tests/test&#95;users.py</code> · depends on <code>src/auth.py</code> via <code>src/users.py</code> · confirmed

Related means connected by imports or naming. It does not mean these tests exercise the changed code.

No related test file was found for: <code>src/admin.py</code>, <code>src/main.py</code>.

## Limitations

- Dynamic imports are not traced.
- The pull request is compared with its merge-base, not the latest base.
- Files using syntax newer than the analysing Python are not parsed.
- Static analysis only: no code is run, imported or installed.
- Some import forms are not supported.
