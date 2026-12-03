<!-- PRSCOPE_REPORT -->
## PRScope impact report

> PRScope reports **potential** impact found by static import analysis.
> A dependency on a changed file does not mean the dependent is broken.

Base `b1e80f5116b7a9b948996cc65c38794c3177191c` · head `8d01c1d6257ecb0561406b6bd93f618da8de066d`
Compared from merge-base `b1e80f5116b7a9b948996cc65c38794c3177191c`

**Status:** the blast radius is computed. Related tests and the potential change impact score are not computed yet.

### Changed Python files (2)

- <code>src/auth.py</code> modified
- <code>src/billing.py</code> modified

### Directly affected (2)

- <code>src/api.py</code> · confirmed
- <code>src/users.py</code> · confirmed

## Limitations

- Dynamic imports are not traced.
- The pull request is compared with its merge-base, not the latest base.
- Files using syntax newer than the analysing Python are not parsed.
- Static analysis only: no code is run, imported or installed.
- Some import forms are not supported.
