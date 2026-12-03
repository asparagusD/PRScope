<!-- PRSCOPE_REPORT -->
## PRScope impact report

> PRScope reports **potential** impact found by static import analysis.
> A dependency on a changed file does not mean the dependent is broken.

Base `6cf5f4e1700b719399f5999964ddf69eb16903db` · head `b75d78d2bc6744e6c648e7f3987d15b1bb8900ac`
Compared from merge-base `6cf5f4e1700b719399f5999964ddf69eb16903db`

**Status:** the blast radius is computed. Related tests and the potential change impact score are not computed yet.

### Changed Python files (1)

- <code>src/a.py</code> modified

### Directly affected (2)

- <code>src/b.py</code> · confirmed
- <code>src/c.py</code> · confirmed

## Limitations

- Dynamic imports are not traced.
- The pull request is compared with its merge-base, not the latest base.
- Files using syntax newer than the analysing Python are not parsed.
- Static analysis only: no code is run, imported or installed.
- Some import forms are not supported.
