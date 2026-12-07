<!-- PRSCOPE_REPORT -->
**Potential change impact: 41/100 · Medium** · head <code>8d01c1d</code>

2 modules depend on a changed file directly; no related test file was found.

> PRScope reports potential impact found by static import analysis. A dependency on a changed file does not mean the dependent is broken.

| Changed | Directly affected | Transitively affected | Related tests | Findings |
|---|---:|---:|---:|---:|
| 2 Python | 2 | 0 | 0 | 0 |

### Changed files (2)

- <code>src/auth&#46;py</code> · modified · +1 −1
- <code>src/billing&#46;py</code> · modified · +1 −1

### Directly affected (2)

- <code>src/api&#46;py</code> imports <code>src/billing&#46;py</code> (line 1) · confirmed
- <code>src/users&#46;py</code> imports <code>src/auth&#46;py</code> (line 1) · confirmed

### Transitively affected (0)

None found.

### Related tests

#### By import (0)

No test file imports a changed or affected module.

#### Changed modules no test imports (2)

- <code>src/auth&#46;py</code>
- <code>src/billing&#46;py</code>

Related means connected by imports or naming. It does not mean these tests exercise the changed code.

### Potential change impact

| Factor | Value | Weight | Points |
|---|---:|---:|---:|
| Direct reach | 2 (full at 32) | 25 | 8 |
| Transitive reach | 2 (full at 10) | 20 | 4 |
| Hub position | 3 (full at 3) | 15 | 15 |
| Change breadth | 2 (full at 16) | 10 | 4 |
| Test gap | 2 (full at 3) | 15 | 10 |
| Structural flags | 0 (full at 15) | 15 | 0 |
| **Total** | | 100 | **41** |

<details>
<summary>Why each factor scored</summary>

- Direct reach: 2 modules import a changed module directly.
- Transitive reach: 2 of 4 source modules import a changed module directly or through other modules.
- Hub position: <code>src/auth&#46;py</code> is imported by 2 modules; 3 of the 3 other source modules are imported by fewer.
- Change breadth: 2 Python source modules changed.
- Test gap: 2 changed source modules have no test file that imports them.
- Structural flags: No structural flags.

</details>

> Potential change impact summarises, from 0 to 100, how far this change reaches through the repository's import graph: how many modules import the changed code, how central the changed modules are, how many changed, whether a test imports them, and structural signals such as an import that no longer resolves. It is not the chance that the change contains a defect, it is not a judgement of code quality, and it is not advice to merge or not to merge. Its weights are uncalibrated: no defect data was used to choose them.

<details open>
<summary>Graph of the nearest dependents</summary>

```mermaid
graph RL
  n0["src/api.py"]
  n1["src/auth.py"]
  n2["src/billing.py"]
  n3["src/users.py"]
  n0 -->|confirmed| n2
  n2 -->|confirmed| n1
  n3 -->|confirmed| n1
  classDef changed stroke-width:3px
  class n1,n2 changed
```

Each arrow points from an importing module to the changed file it imports and is labelled with its basis; thick borders are changed files; imports are read at the head, and a deleted or renamed file's at the merge-base.

</details>

### Limitations

- Dynamic imports, plugins and framework registration are not traced.
- The pull request is compared with its merge-base, not the latest base.
- Files using syntax newer than the analysing Python are not parsed.
- Static analysis only. No code was executed.
- Not supported: `sys.path` or `sys.modules` changes; `.pth` files, import hooks, editable installs, `PYTHONPATH`; `pkgutil` and `pkg_resources` namespace declarations; computed `importlib` or `__import__` names, `getattr` indirection, `exec`, `eval`; plugin entry points; lazy imports switched on outside the source; framework string references (`INSTALLED_APPS`, `"app.models.User"`, task names); stub files (`.pyi`) and compiled extensions.

<sub>PRScope <code>normalised</code> · base b1e80f5116b7a9b948996cc65c38794c3177191c · head 8d01c1d6257ecb0561406b6bd93f618da8de066d · configuration: defaults, roots <code>src</code>, <code>&#46;</code></sub>
