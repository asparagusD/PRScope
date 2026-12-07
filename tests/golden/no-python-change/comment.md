<!-- PRSCOPE_REPORT -->
**Potential change impact: 0/100 · Low** · no Python source module changed · head <code>4b18c34</code>

> PRScope reports potential impact found by static import analysis. A dependency on a changed file does not mean the dependent is broken.

| Changed | Directly affected | Transitively affected | Related tests | Findings |
|---|---:|---:|---:|---:|
| 0 Python, 1 other | 0 | 0 | 0 | 0 |

### Changed files (0)

No Python file changed.

1 other file changed.

### Potential change impact

No Python source module changed; no impact was scored.

> Potential change impact summarises, from 0 to 100, how far this change reaches through the repository's import graph: how many modules import the changed code, how central the changed modules are, how many changed, whether a test imports them, and structural signals such as an import that no longer resolves. It is not the chance that the change contains a defect, it is not a judgement of code quality, and it is not advice to merge or not to merge. Its weights are uncalibrated: no defect data was used to choose them.

### Limitations

- Dynamic imports, plugins and framework registration are not traced.
- The pull request is compared with its merge-base, not the latest base.
- Files using syntax newer than the analysing Python are not parsed.
- Static analysis only. No code was executed.
- Not supported: `sys.path` or `sys.modules` changes; `.pth` files, import hooks, editable installs, `PYTHONPATH`; `pkgutil` and `pkg_resources` namespace declarations; computed `importlib` or `__import__` names, `getattr` indirection, `exec`, `eval`; plugin entry points; lazy imports switched on outside the source; framework string references (`INSTALLED_APPS`, `"app.models.User"`, task names); stub files (`.pyi`) and compiled extensions.

<sub>PRScope <code>normalised</code> · base a5c144d0e7b0d868b0ec97acad5da335bff8d780 · head 4b18c344473458bc6dc27e83c967a2e2fdd97c8e · configuration: defaults, roots <code>&#46;</code></sub>
