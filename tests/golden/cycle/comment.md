<!-- PRSCOPE_REPORT -->
**Potential change impact: 34/100 · Medium** · head <code>b75d78d</code>

2 modules depend on a changed file directly; no related test file was found.

> PRScope reports potential impact found by static import analysis. A dependency on a changed file does not mean the dependent is broken.

| Changed | Directly affected | Transitively affected | Related tests | Findings |
|---|---:|---:|---:|---:|
| 1 Python | 2 | 0 | 0 | 0 |

### Changed files (1)

- <code>src/a&#46;py</code> · modified · +1 −1

### Directly affected (2)

- <code>src/b&#46;py</code> imports <code>src/a&#46;py</code> (line 1) · confirmed
- <code>src/c&#46;py</code> imports <code>src/a&#46;py</code> (line 1) · confirmed

### Transitively affected (0)

None found.

### Related tests

#### By import (0)

No test file imports a changed or affected module.

#### Changed modules no test imports (1)

- <code>src/a&#46;py</code>

Related means connected by imports or naming. It does not mean these tests exercise the changed code.

### Potential change impact

| Factor | Value | Weight | Points |
|---|---:|---:|---:|
| Direct reach | 2 (full at 32) | 25 | 8 |
| Transitive reach | 2 (full at 10) | 20 | 4 |
| Hub position | 7 (full at 7) | 15 | 15 |
| Change breadth | 1 (full at 16) | 10 | 2 |
| Test gap | 1 (full at 3) | 15 | 5 |
| Structural flags | 0 (full at 15) | 15 | 0 |
| **Total** | | 100 | **34** |

<details>
<summary>Why each factor scored</summary>

- Direct reach: 2 modules import a changed module directly.
- Transitive reach: 2 of 8 source modules import a changed module directly or through other modules.
- Hub position: <code>src/a&#46;py</code> is imported by 2 modules; 7 of the 7 other source modules are imported by fewer.
- Change breadth: 1 Python source module changed.
- Test gap: 1 changed source module has no test file that imports it.
- Structural flags: No structural flags.

</details>

> Potential change impact summarises, from 0 to 100, how far this change reaches through the repository's import graph: how many modules import the changed code, how central the changed modules are, how many changed, whether a test imports them, and structural signals such as an import that no longer resolves. It is not the chance that the change contains a defect, it is not a judgement of code quality, and it is not advice to merge or not to merge. Its weights are uncalibrated: no defect data was used to choose them.

<details open>
<summary>Graph of the nearest dependents</summary>

```mermaid
graph RL
  n0["src/a.py"]
  n1["src/b.py"]
  n2["src/c.py"]
  n1 -->|confirmed| n0
  n2 -->|confirmed| n0
  classDef changed stroke-width:3px
  class n0 changed
```

Each arrow points from an importing module to the changed file it imports and is labelled with its basis; thick borders are changed files; imports are read at the head, and a deleted or renamed file's at the merge-base.

</details>

### Limitations

- Dynamic imports, plugins and framework registration are not traced.
- The pull request is compared with its merge-base, not the latest base.
- Files using syntax newer than the analysing Python are not parsed.
- Static analysis only. No code was executed.
- Not supported: `sys.path` or `sys.modules` changes; `.pth` files, import hooks, editable installs, `PYTHONPATH`; `pkgutil` and `pkg_resources` namespace declarations; computed `importlib` or `__import__` names, `getattr` indirection, `exec`, `eval`; plugin entry points; lazy imports switched on outside the source; framework string references (`INSTALLED_APPS`, `"app.models.User"`, task names); stub files (`.pyi`) and compiled extensions.

<sub>PRScope <code>normalised</code> · base 6cf5f4e1700b719399f5999964ddf69eb16903db · head b75d78d2bc6744e6c648e7f3987d15b1bb8900ac · configuration: defaults, roots <code>src</code>, <code>&#46;</code></sub>
