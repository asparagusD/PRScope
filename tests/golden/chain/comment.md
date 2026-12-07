<!-- PRSCOPE_REPORT -->
**Potential change impact: 38/100 · MEDIUM** · head <code>d1db10d</code>

> PRScope reports potential impact found by static import analysis. A dependency on a changed file does not mean the dependent is broken.

| Changed | Directly affected | Transitively affected | Related tests | Findings |
|---|---:|---:|---:|---:|
| 1 Python | 3 | 1 | 0 | 0 |

### Changed files (1)

- <code>src/auth&#46;py</code> · modified · +4 −0

### Directly affected (3)

- <code>src/admin&#46;py</code> imports <code>src/auth&#46;py</code> (line 1) · confirmed
- <code>src/payments&#46;py</code> imports <code>src/auth&#46;py</code> (line 1) · confirmed
- <code>src/users&#46;py</code> imports <code>src/auth&#46;py</code> (line 1) · confirmed

### Transitively affected (1)

- <code>src/main&#46;py</code> · 2 hops via <code>src/users&#46;py</code> to <code>src/auth&#46;py</code> · confirmed

### Test impact

#### By import (0)

No test file imports a changed or affected module.

#### Changed modules no test imports (1)

- <code>src/auth&#46;py</code>

Related means connected by imports or naming. It does not mean these tests exercise the changed code.

### Potential change impact

| Factor | Value | Weight | Points | Reason |
|---|---:|---:|---:|---|
| Direct reach | 3 (full at 32) | 25 | 8 | 3 modules import a changed module directly. |
| Transitive reach | 4 (full at 10) | 20 | 8 | 4 of 5 source modules import a changed module directly or through other modules. |
| Hub position | 4 (full at 4) | 15 | 15 | <code>src/auth&#46;py</code> is imported by 3 modules; 4 of the 4 other source modules are imported by fewer. |
| Change breadth | 1 (full at 16) | 10 | 2 | 1 Python source module changed. |
| Test gap | 1 (full at 3) | 15 | 5 | 1 changed source module has no test file that imports it. |
| Structural flags | 0 (full at 15) | 15 | 0 | No structural flags. |
| **Total** | | 100 | **38** | |

> Potential change impact summarises, from 0 to 100, how far this change reaches through the repository's import graph: how many modules import the changed code, how central the changed modules are, how many changed, whether a test imports them, and structural signals such as an import that no longer resolves. It is not the chance that the change contains a defect, it is not a judgement of code quality, and it is not advice to merge or not to merge. Its weights are uncalibrated: no defect data was used to choose them.

### Import graph

```mermaid
graph RL
  n0["src/admin.py"]
  n1["src/auth.py"]
  n2["src/main.py"]
  n3["src/payments.py"]
  n4["src/users.py"]
  n0 --> n1
  n2 --> n4
  n3 --> n1
  n4 --> n1
  classDef changed stroke-width:3px
  class n1 changed
```

Arrows point from the importing file; dotted arrows are conditional imports; thick borders are changed files.

### Limitations

- Dynamic imports, plugins and framework registration are not traced.
- The pull request is compared with its merge-base, not the latest base.
- Files using syntax newer than the analysing Python are not parsed.
- Static analysis only. No code was executed.
- Not supported: `sys.path` or `sys.modules` changes; `.pth` files, import hooks, editable installs, `PYTHONPATH`; `pkgutil` and `pkg_resources` namespace declarations; computed `importlib` or `__import__` names, `getattr` indirection, `exec`, `eval`; plugin entry points; lazy imports switched on outside the source; framework string references (`INSTALLED_APPS`, `"app.models.User"`, task names); stub files (`.pyi`) and compiled extensions.

<sub>PRScope <code>normalised</code> · base <code>0e0e023</code> · head <code>d1db10d</code> · configuration: pyproject.toml at the merge-base, roots <code>src</code>, <code>&#46;</code></sub>
