<!-- PRSCOPE_REPORT -->
**Potential change impact: 23/100 · Low** · head <code>032ac43</code>

No module was found to depend on a changed file; no related test file was found.

> PRScope reports potential impact found by static import analysis. A dependency on a changed file does not mean the dependent is broken.

| Changed | Directly affected | Transitively affected | Related tests | Findings |
|---|---:|---:|---:|---:|
| 8 Python | 0 | 0 | 0 | 0 |

### Changed files (8)

- <code>--output&#61;x&#46;py</code> · modified · +1 −1
- <code>-leading-dash&#46;py</code> · modified · +1 −1
- <code>&#60;&#33;-- PRSCOPE&#95;REPORT --&#62;&#46;py</code> · modified · +1 −1
- <code>a&#60;/script&#62;b&#46;py</code> · modified · +1 −1
- <code>dir with spaces/my file&#46;py</code> · modified · +1 −1
- <code>pkg/é/模块/🙂&#46;py</code> · modified · +1 −1
- <code>quotes/&#34;double&#34; &#39;single&#39;&#46;py</code> · modified · +1 −1
- <code>we&#96;ird&#124;&#60;b&#62;&#64;user&#46;py</code> · modified · +1 −1

### Directly affected (0)

None found.

### Transitively affected (0)

None found.

### Related tests

#### By import (0)

No test file imports a changed or affected module.

#### Changed modules no test imports (8)

- <code>--output&#61;x&#46;py</code>
- <code>-leading-dash&#46;py</code>
- <code>&#60;&#33;-- PRSCOPE&#95;REPORT --&#62;&#46;py</code>
- <code>a&#60;/script&#62;b&#46;py</code>
- <code>dir with spaces/my file&#46;py</code>
- <code>pkg/é/模块/🙂&#46;py</code>
- <code>quotes/&#34;double&#34; &#39;single&#39;&#46;py</code>
- <code>we&#96;ird&#124;&#60;b&#62;&#64;user&#46;py</code>

Related means connected by imports or naming. It does not mean these tests exercise the changed code.

### Potential change impact

| Factor | Value | Weight | Points |
|---|---:|---:|---:|
| Direct reach | 0 (full at 32) | 25 | 0 |
| Transitive reach | 0 (full at 10) | 20 | 0 |
| Hub position | 0 (full at 7) | 15 | 0 |
| Change breadth | 8 (full at 16) | 10 | 8 |
| Test gap | 8 (full at 3) | 15 | 15 |
| Structural flags | 0 (full at 15) | 15 | 0 |
| **Total** | | 100 | **23** |

<details>
<summary>Why each factor scored</summary>

- Direct reach: 0 modules import a changed module directly.
- Transitive reach: 0 of 8 source modules import a changed module directly or through other modules.
- Hub position: <code>--output&#61;x&#46;py</code> is imported by 0 modules; 0 of the 7 other source modules are imported by fewer.
- Change breadth: 8 Python source modules changed.
- Test gap: 8 changed source modules have no test file that imports them.
- Structural flags: No structural flags.

</details>

> Potential change impact summarises, from 0 to 100, how far this change reaches through the repository's import graph: how many modules import the changed code, how central the changed modules are, how many changed, whether a test imports them, and structural signals such as an import that no longer resolves. It is not the chance that the change contains a defect, it is not a judgement of code quality, and it is not advice to merge or not to merge. Its weights are uncalibrated: no defect data was used to choose them.

### Limitations

- Dynamic imports, plugins and framework registration are not traced.
- The pull request is compared with its merge-base, not the latest base.
- Files whose names cannot be shown safely were skipped (`path-rejected`): 3.
- Files using syntax newer than the analysing Python are not parsed.
- Static analysis only. No code was executed.
- Not supported: `sys.path` or `sys.modules` changes; `.pth` files, import hooks, editable installs, `PYTHONPATH`; `pkgutil` and `pkg_resources` namespace declarations; computed `importlib` or `__import__` names, `getattr` indirection, `exec`, `eval`; plugin entry points; lazy imports switched on outside the source; framework string references (`INSTALLED_APPS`, `"app.models.User"`, task names); stub files (`.pyi`) and compiled extensions.

<sub>PRScope <code>normalised</code> · base e9fa76dfc6fe779bfade5b4bbbf37cffa2cf9588 · head 032ac43b981e1390c9052c5f5364289630628a45 · configuration: defaults, roots <code>&#46;</code></sub>
