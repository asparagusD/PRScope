<!-- PRSCOPE_REPORT -->
## PRScope impact report

> PRScope reports **potential** impact found by static import analysis.
> A dependency on a changed file does not mean the dependent is broken.

Base `41b7a0225ac926e1fa81e6bef6b9d305eb79a70c` · head `5c971fc24020e699e7ea8600b9c13540de3a9eac`
Compared from merge-base `41b7a0225ac926e1fa81e6bef6b9d305eb79a70c`

**Status:** the blast radius is computed. Related tests and the potential change impact score are not computed yet.

### Changed Python files (1)

- <code>src/auth.py</code> deleted

### Findings (2)

- <code>src/admin.py</code> `import-no-longer-resolves`: line <code>1</code>, module <code>auth</code>, target <code>src/auth.py</code>
- <code>src/users.py</code> `import-no-longer-resolves`: line <code>1</code>, module <code>auth</code>, target <code>src/auth.py</code>

### Directly affected (2)

- <code>src/admin.py</code> · confirmed
- <code>src/users.py</code> · confirmed

## Limitations

- Dynamic imports are not traced.
- The pull request is compared with its merge-base, not the latest base.
- Files using syntax newer than the analysing Python are not parsed.
- Static analysis only: no code is run, imported or installed.
- Some import forms are not supported.
