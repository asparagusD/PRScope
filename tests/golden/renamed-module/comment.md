<!-- PRSCOPE_REPORT -->
## PRScope impact report

> PRScope reports **potential** impact found by static import analysis.
> A dependency on a changed file does not mean the dependent is broken.

Base `41b7a0225ac926e1fa81e6bef6b9d305eb79a70c` · head `8772e26844e6bac5f8de48750faf8bf8a54fd57f`
Compared from merge-base `41b7a0225ac926e1fa81e6bef6b9d305eb79a70c`

**Status:** import analysis is not implemented yet. Only the changed files were listed, and no impact was scored.

### Changed Python files (2)

- <code>src/authentication.py</code> renamed from <code>src/auth.py</code>
- <code>src/users.py</code> modified

## Limitations

- Dynamic imports are not traced.
- The pull request is compared with its merge-base, not the latest base.
- Files using syntax newer than the analysing Python are not parsed.
- Static analysis only: no code is run, imported or installed.
- Some import forms are not supported.
