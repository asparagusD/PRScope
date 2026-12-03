<!-- PRSCOPE_REPORT -->
## PRScope impact report

> PRScope reports **potential** impact found by static import analysis.
> A dependency on a changed file does not mean the dependent is broken.

Base `0e0e023288308d129e7d588355312387e30ef5be` · head `d1db10de0c0b97ff7163700d59e43a9f203e4a7b`
Compared from merge-base `0e0e023288308d129e7d588355312387e30ef5be`

**Status:** the blast radius is computed. Related tests and the potential change impact score are not computed yet.

### Changed Python files (1)

- <code>src/auth.py</code> modified

### Directly affected (3)

- <code>src/admin.py</code> · confirmed
- <code>src/payments.py</code> · confirmed
- <code>src/users.py</code> · confirmed

### Transitively affected (1)

- <code>src/main.py</code> · confirmed · 2 hops via <code>src/users.py</code>

## Limitations

- Dynamic imports are not traced.
- The pull request is compared with its merge-base, not the latest base.
- Files using syntax newer than the analysing Python are not parsed.
- Static analysis only: no code is run, imported or installed.
- Some import forms are not supported.
