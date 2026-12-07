// The report's words for findings, test relations and limitations, as the Python reporter
// prints them (reporting/markdown.py). words.test.ts holds them equal to the goldens, so the
// explorer, the comment and the CLI say the same thing about the same record.
import { plural } from '$web/ui/text';
import type { Report } from './data/report.gen';

type Finding = Report['findings'][number];
type Test = Report['tests'][number];
type Basis = Test['basis'];

/** markdown.py BASIS_WORDS. */
export const BASIS_PHRASE: Readonly<Record<Basis, string>> = {
  confirmed: 'confirmed',
  conditional: 'conditional',
  heuristic: 'heuristic (naming)',
  'not-analysed': 'not analysed',
};

/** SPEC §5 F4, verbatim: what "related" means, under every test list. */
export const RELATED_MEANS =
  'Related means connected by imports or naming. It does not mean these tests exercise the changed code.';

/** What a finding is, when a change has none (the Findings panel and the List's tab). */
export const NO_FINDINGS =
  'Findings flag unusual things, such as an import that no longer resolves; this change has none.';

export const FINDING_SEVERITY: Readonly<Record<Finding['severity'], string>> = {
  notice: 'Notice',
  info: 'Info',
};

/** One finding as a sentence: markdown.py `_finding`. */
export function findingSentence(f: Finding): string {
  const e = new Map(f.evidence.map(([key, value]) => [key, value]));
  const get = (key: string) => e.get(key as Finding['evidence'][number][0]) ?? '';
  const line = e.has('line') ? ` (line ${get('line')})` : '';
  const moved =
    get('roots_changed') === 'true' ? '; the default source roots moved in this pull request' : '';
  const int = (key: string) => Number.parseInt(get(key) || '0', 10);
  switch (f.code) {
    case 'import-no-longer-resolves':
      return `${f.subject} imports ${get('module')}${line}, which reached ${get('target')} at the merge-base and no longer resolves${moved}.`;
    case 'import-dropped-in-change':
      return `${f.subject} no longer imports ${get('module')}, which reached ${get('target')}${moved}.`;
    case 'config-changed-in-pr':
      return `This pull request changes ${plural(int('keys'), 'key', 'keys')} of [tool.prscope]; the merge-base's configuration applies until it is merged.`;
    case 'init-changed': {
      const only = int('package_init_only');
      const extra = only ? `, ${only} of them only through package initialisation` : '';
      return `${f.subject} changed; ${plural(int('dependents'), 'module', 'modules')} depend on it${extra}.`;
    }
    case 'packaging-changed':
      return `${f.subject} changed; it is a packaging file (${get('file')}).`;
    case 'parse-failed-in-change':
      return `${f.subject} changed and could not be parsed (${get('diagnostic')}); its own imports are not known.`;
    case 'dynamic-import-in-change':
      return `${f.subject} changed and has ${plural(int('sites'), 'dynamic import call', 'dynamic import calls')}${line}; they are not traced.`;
  }
}

/** One test relation: markdown.py `_relation`, without the basis, which the UI draws. */
export function relationSentence(t: Test): string {
  if (t.relation === 'imports-changed') return `${t.path} imports ${t.subject}`;
  if (t.relation === 'imports-affected' && t.via !== null) {
    const hops = t.hops !== null ? `${t.hops} hops` : 'several hops';
    return `${t.path} depends on ${t.subject} via ${t.via} (${hops})`;
  }
  return `${t.path}: its file name matches ${t.subject}; no import found`;
}

export const LIMITATION_TEXT: Readonly<Record<string, string>> = {
  'dynamic-not-traced': 'Dynamic imports, plugins and framework registration are not traced.',
  'merge-base-only': 'The pull request is compared with its merge-base, not the latest base',
  'python-version': 'Files using syntax newer than the analysing Python are not parsed.',
  'static-only': 'Static analysis only. No code was executed.',
  'unsupported-imports': 'Some import forms are not supported.',
};

export const DIAGNOSTIC_TEXT: Readonly<Record<string, string>> = {
  'shallow-history':
    'No merge-base was found: the clone is shallow, or the two commits share no history',
  'ignored-status': 'Changes with a status PRScope does not handle were ignored',
  'path-rejected': 'Files whose names cannot be shown safely were skipped',
  'symlink-skipped': 'Symbolic links were not followed or read',
  'submodule-skipped': 'Submodules were not read',
  'too-large': 'Files over the size limit were not read',
  'too-many-files': 'The Python file count passed the limit; the rest were not analysed',
  'multiple-merge-bases': 'Several merge-bases exist; the first by id was used',
  'numstat-unknown': 'Line counts are unknown for some files',
  'rename-limit-hit': 'Rename detection stopped at its limit',
  'partial-clone': 'Some file contents are missing from this clone',
  'config-invalid': 'Configuration values were invalid; their defaults were used',
  'config-unreadable': 'The configuration could not be read; defaults were used',
  'bad-root': 'Configured source roots were not found',
  'roots-suspect': 'The source roots look misconfigured',
  'syntax-error': 'Files could not be parsed (syntax errors)',
  'null-bytes': 'Files contain NUL bytes and were not parsed',
  'decode-error': 'Files could not be decoded and were not parsed',
  'too-deep': 'Files nest too deeply and were not parsed',
  'out-of-memory': 'Files ran out of memory while parsing',
  'too-many-imports': 'Files have too many imports and were not analysed',
  'unresolved-internal': 'Imports name this repository but reach no file',
  'unresolved-relative': 'Relative imports reach no file',
  'ambiguous-module': 'Module names resolve to more than one file; the first was used',
  'other-project': 'Imports reach another project and were not followed',
  'shadows-stdlib': 'Repository modules share a standard-library name',
  'shadows-dependency': "Repository modules share a dependency's name",
  'shadowed-module': 'Some modules are shadowed by another file of the same name',
  'namespace-open': 'Namespace packages may have portions outside the repository',
  'possibly-internal': 'Imports that look external may be repository code',
  'not-importable': 'Files are not importable by their path',
  'excluded-target': 'Imports reach excluded files',
  'dynamic-import': 'Dynamic import calls were detected and not traced',
  'name-match-ambiguous': 'Test file names match more than one module',
  'limit-hit': 'A limit cut the analysis or the report',
  'internal-error': 'Internal errors stopped part of the analysis',
};

/** The report's limitations as lines: markdown.py `limitations`, in report order. Never
 *  empty: the fixed limitations are in every report. */
export function limitationLines(report: Report): string[] {
  const lines = report.limitations.map(({ code, count }) => {
    const fixed = LIMITATION_TEXT[code];
    if (fixed !== undefined) {
      if (code !== 'merge-base-only') return fixed;
      const behind = count ? ` (${plural(count, 'commit', 'commits')} behind)` : '';
      return `${fixed}${behind}.`;
    }
    const text = DIAGNOSTIC_TEXT[code] ?? 'Other analysis problems';
    // The file cap names the files it left out, not its count of diagnostics (C13.2).
    const found = Math.max(
      ...report.diagnostics.map((d) =>
        d.code === 'too-many-files' && /^\d+$/.test(d.detail) ? Number(d.detail) : -1,
      ),
    );
    if (code === 'too-many-files' && found >= 0)
      return `${text} (${code}): ${plural(found, 'Python file', 'Python files')} found, ${report.stats.python_files.toLocaleString('en-US')} analysed.`;
    return `${text} (${code}): ${count}.`;
  });
  const missing = report.stats.not_analysed;
  if (missing)
    lines.push(
      `${plural(missing, 'Python file', 'Python files')} could not be analysed; they may also depend on the change.`,
    );
  const cut = Object.entries(report.truncation).sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0));
  if (cut.length > 0)
    lines.push(
      `report.json lists were cut to fit its size limits: ${cut.map(([name, total]) => `${name} (${total})`).join(', ')}.`,
    );
  return lines;
}

/** A heuristic relation that is not one test record: an ambiguous name match or a changed
 *  conftest.py (markdown.py `tests_by_heuristic`). Always heuristic; never traversed. */
export interface HeuristicLine {
  readonly kind: 'ambiguous' | 'conftest';
  /** The file the line is about: the subject, or the conftest.py. */
  readonly path: string;
  readonly text: string;
  /** "naming" or "directory": what the heuristic rests on. */
  readonly on: 'naming' | 'directory';
}

export function heuristicLines(report: Report): HeuristicLine[] {
  return [
    ...report.ambiguous_name_matches.map((entry): HeuristicLine => ({
      kind: 'ambiguous',
      path: entry.subject,
      text: `File names match ${entry.subject} but cannot be told apart, so none is counted: ${entry.candidates.join(', ')}`,
      on: 'naming',
    })),
    ...report.conftest_scopes.map((scope): HeuristicLine => ({
      kind: 'conftest',
      path: scope.conftest,
      text: `${scope.conftest} changed; it may affect ${plural(scope.count, 'test file', 'test files')} under ${scope.directory || '.'}`,
      on: 'directory',
    })),
  ];
}

/** A changed module no test file imports, with the test files whose names match it. */
export function untestedLine(entry: Report['no_importing_test'][number]): string {
  return entry.name_matches.length > 0
    ? `${entry.path} (file name matches ${entry.name_matches.join(', ')})`
    : entry.path;
}
