<!-- PRSCOPE_REPORT -->
**Potential change impact: 33/100 · Medium** · head <code>e285415</code>

3 modules depend on a changed file directly and 1 more through them; 3 test files are related: 3 import a changed or affected module.

> PRScope reports potential impact found by static import analysis. A dependency on a changed file does not mean the dependent is broken.

| Changed | Directly affected | Transitively affected | Related tests | Findings |
|---|---:|---:|---:|---:|
| 1 Python | 3 | 1 | 3 | 0 |

### Changed files (1)

- <code>src/auth&#46;py</code> · modified · +4 −0

### Directly affected (3)

- <code>src/admin&#46;py</code> imports <code>src/auth&#46;py</code> (line 1) · confirmed
- <code>src/payments&#46;py</code> imports <code>src/auth&#46;py</code> (line 1) · confirmed
- <code>src/users&#46;py</code> imports <code>src/auth&#46;py</code> (line 1) · confirmed

### Transitively affected (1)

- <code>src/main&#46;py</code> · 2 hops via <code>src/users&#46;py</code> to <code>src/auth&#46;py</code> · confirmed

### Related tests

#### By import (3)

- <code>tests/test&#95;auth&#46;py</code> imports <code>src/auth&#46;py</code> · confirmed
- <code>tests/test&#95;payments&#46;py</code> depends on <code>src/auth&#46;py</code> via <code>src/payments&#46;py</code> (2 hops) · confirmed
- <code>tests/test&#95;users&#46;py</code> depends on <code>src/auth&#46;py</code> via <code>src/users&#46;py</code> (2 hops) · confirmed

Related means connected by imports or naming. It does not mean these tests exercise the changed code.

### Potential change impact

| Factor | Value | Weight | Points |
|---|---:|---:|---:|
| Direct reach | 3 (full at 32) | 25 | 8 |
| Transitive reach | 4 (full at 10) | 20 | 8 |
| Hub position | 5 (full at 5) | 15 | 15 |
| Change breadth | 1 (full at 16) | 10 | 2 |
| Test gap | 0 (full at 3) | 15 | 0 |
| Structural flags | 0 (full at 15) | 15 | 0 |
| **Total** | | 100 | **33** |

<details>
<summary>Why each factor scored</summary>

- Direct reach: 3 modules import a changed module directly.
- Transitive reach: 4 of 6 source modules import a changed module directly or through other modules.
- Hub position: <code>src/auth&#46;py</code> is imported by 3 modules; 5 of the 5 other source modules are imported by fewer.
- Change breadth: 1 Python source module changed.
- Test gap: Every changed source module has a test file that imports it.
- Structural flags: No structural flags.

</details>

> Potential change impact summarises, from 0 to 100, how far this change reaches through the repository's import graph: how many modules import the changed code, how central the changed modules are, how many changed, whether a test imports them, and structural signals such as an import that no longer resolves. It is not the chance that the change contains a defect, it is not a judgement of code quality, and it is not advice to merge or not to merge. Its weights are uncalibrated: no defect data was used to choose them.

<details open>
<summary>Graph of the nearest dependents</summary>

```mermaid
graph RL
  n0["src/admin.py"]
  n1["src/auth.py"]
  n3["src/payments.py"]
  n4["src/users.py"]
  n0 -->|confirmed| n1
  n3 -->|confirmed| n1
  n4 -->|confirmed| n1
  classDef changed stroke-width:3px
  class n1 changed
```

Each arrow points from an importing module to the changed file it imports and is labelled with its basis; thick borders are changed files; imports are read at the head, and a deleted or renamed file's at the merge-base.

</details>

### Limitations

- Dynamic imports, plugins and framework registration are not traced.
- The pull request is compared with its merge-base, not the latest base.
- Files using syntax newer than the analysing Python are not parsed.
- Static analysis only. No code was executed.
- Not supported: `sys.path` or `sys.modules` changes; `.pth` files, import hooks, editable installs, `PYTHONPATH`; `pkgutil` and `pkg_resources` namespace declarations; computed `importlib` or `__import__` names, `getattr` indirection, `exec`, `eval`; plugin entry points; lazy imports switched on outside the source; framework string references (`INSTALLED_APPS`, `"app.models.User"`, task names); stub files (`.pyi`) and compiled extensions.

<sub>PRScope <code>normalised</code> · base a24caf0926a522937c38327077892dc247038406 · head e285415ab58aef033841dd43c07b0b6b2d8fcc71 · configuration: pyproject.toml at the merge-base, roots <code>src</code>, <code>&#46;</code></sub>
