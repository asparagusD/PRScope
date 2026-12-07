<!-- PRSCOPE_REPORT -->
**Potential change impact: 31/100 · MEDIUM** · head <code>f58c5f6</code>

> PRScope reports potential impact found by static import analysis. A dependency on a changed file does not mean the dependent is broken.

| Changed | Directly affected | Transitively affected | Related tests | Findings |
|---|---:|---:|---:|---:|
| 15 Python, 122 other | 4 | 0 | 2 | 0 |

### Changed files (15)

- <code>src/prscope/cli&#46;py</code> · modified · +53 −5
- <code>src/prscope/github/artifacts&#46;py</code> · modified · +25 −4
- <code>src/prscope/reporting/html&#46;py</code> · added · +57 −0
- <code>src/prscope/reporting/markdown&#46;py</code> · modified · +43 −1
- <code>tests/integration/test&#95;wheel&#46;py</code> · added · +30 −0
- <code>tests/publish/test&#95;run&#46;py</code> · modified · +113 −3
- <code>tests/test&#95;cli&#95;render&#46;py</code> · modified · +34 −0
- <code>tests/tools/test&#95;dev&#95;web&#95;step&#46;py</code> · modified · +11 −0
- <code>tests/tools/test&#95;samples&#46;py</code> · added · +66 −0
- <code>tests/unit/reporting/test&#95;explorer&#95;template&#46;py</code> · added · +73 −0

<details>
<summary>Show 5 more files</summary>

- <code>tests/unit/reporting/test&#95;html&#46;py</code> · added · +75 −0
- <code>tests/unit/reporting/test&#95;markdown&#46;py</code> · modified · +37 −0
- <code>tools/dev&#46;py</code> · modified · +37 −4
- <code>tools/explorer&#95;pages&#46;py</code> · added · +57 −0
- <code>tools/samples&#46;py</code> · added · +117 −0

</details>

122 other files changed.

### Directly affected (4)

- <code>src/prscope/&#95;&#95;main&#95;&#95;&#46;py</code> imports <code>src/prscope/cli&#46;py</code> (line 3) · confirmed
- <code>src/prscope/github/run&#46;py</code> imports <code>src/prscope/github/artifacts&#46;py</code> (line 33) · confirmed
- <code>src/prscope/reporting/notices&#46;py</code> imports <code>src/prscope/reporting/markdown&#46;py</code> (line 11) · confirmed
- <code>src/prscope/reporting/summary&#46;py</code> imports <code>src/prscope/reporting/markdown&#46;py</code> (line 15) · confirmed

### Transitively affected (0)

None found.

### Test impact

#### By import (2)

- <code>tests/integration/test&#95;gate&#95;g5&#46;py</code> imports <code>src/prscope/reporting/markdown&#46;py</code> · confirmed
- <code>tests/test&#95;cli&#95;publish&#46;py</code> imports <code>src/prscope/cli&#46;py</code> · confirmed

Related means connected by imports or naming. It does not mean these tests exercise the changed code.

### Potential change impact

| Factor | Value | Weight | Points | Reason |
|---|---:|---:|---:|---|
| Direct reach | 4 (full at 32) | 25 | 12 | 4 modules import a changed module directly. |
| Transitive reach | 4 (full at 17) | 20 | 4 | 4 of 65 source modules import a changed module directly or through other modules. |
| Hub position | 42 (full at 64) | 15 | 9 | <code>src/prscope/reporting/markdown&#46;py</code> is imported by 3 modules; 42 of the 64 other source modules are imported by fewer. |
| Change breadth | 7 (full at 16) | 10 | 6 | 7 Python source modules changed. |
| Test gap | 0 (full at 3) | 15 | 0 | Every changed source module has a test file that imports it. |
| Structural flags | 0 (full at 15) | 15 | 0 | No structural flags. |
| **Total** | | 100 | **31** | |

> Potential change impact summarises, from 0 to 100, how far this change reaches through the repository's import graph: how many modules import the changed code, how central the changed modules are, how many changed, whether a test imports them, and structural signals such as an import that no longer resolves. It is not the chance that the change contains a defect, it is not a judgement of code quality, and it is not advice to merge or not to merge. Its weights are uncalibrated: no defect data was used to choose them.

### Import graph

```mermaid
graph RL
  n0["src/prscope/__main__.py"]
  n1["src/prscope/cli.py"]
  n2["src/prscope/github/artifacts.py"]
  n3["src/prscope/github/run.py"]
  n4["src/prscope/reporting/html.py"]
  n5["src/prscope/reporting/markdown.py"]
  n6["src/prscope/reporting/notices.py"]
  n7["src/prscope/reporting/summary.py"]
  n8["tests/integration/test_wheel.py"]
  n9["tests/publish/test_run.py"]
  n10["tests/test_cli_render.py"]
  n11["tests/tools/test_dev_web_step.py"]
  n12["tests/tools/test_samples.py"]
  n13["tests/unit/reporting/test_explorer_template.py"]
  n14["tests/unit/reporting/test_html.py"]
  n15["tests/unit/reporting/test_markdown.py"]
  n0 --> n1
  n1 --> n2
  n1 --> n3
  n1 --> n4
  n1 --> n5
  n1 --> n6
  n1 --> n7
  n3 --> n2
  n6 --> n5
  n7 --> n5
  n9 --> n1
  n9 --> n2
  n9 --> n3
  n9 --> n5
  n10 --> n1
  n10 --> n4
  n10 --> n7
  n14 --> n4
  n15 --> n5
  classDef changed stroke-width:3px
  class n1,n2,n4,n5,n8,n9,n10,n11,n12,n13,n14,n15 changed
```

Arrows point from the importing file; dotted arrows are conditional imports; thick borders are changed files.

### Limitations

- Dynamic imports, plugins and framework registration are not traced.
- The pull request is compared with its merge-base, not the latest base.
- Files using syntax newer than the analysing Python are not parsed.
- Static analysis only. No code was executed.
- Not supported: `sys.path` or `sys.modules` changes; `.pth` files, import hooks, editable installs, `PYTHONPATH`; `pkgutil` and `pkg_resources` namespace declarations; computed `importlib` or `__import__` names, `getattr` indirection, `exec`, `eval`; plugin entry points; lazy imports switched on outside the source; framework string references (`INSTALLED_APPS`, `"app.models.User"`, task names); stub files (`.pyi`) and compiled extensions.

<sub>PRScope <code>normalised</code> · base <code>98586ae</code> · head <code>f58c5f6</code> · configuration: pyproject.toml at the merge-base, roots <code>src</code>, <code>tests</code>, <code>&#46;</code></sub>
