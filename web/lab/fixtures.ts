// Lab data. Demo values come from the 3541022 report the handoff draws; worst-case values are
// break-ui's: the longest or strangest values a pull request can really carry. Dev-only.
const cp = (...points: number[]) => String.fromCodePoint(...points);

const hebrew = cp(0x05e9, 0x05dc, 0x05d5, 0x05dd);
const arabic = cp(0x0645, 0x0644, 0x0641);
const longPath =
  'src/' +
  Array.from({ length: 24 }, (_, i) => `deeply_nested_package_level_${i}`).join('/') +
  '/report_schema_migrations.py';

export interface PathItem {
  id: string;
  note: string;
  path: string;
  test: boolean;
}

export const paths: { demo: PathItem[]; worst: PathItem[] } = {
  demo: [
    { id: 'graph', note: 'source', path: 'src/prscope/reporting/graph.py', test: false },
    { id: 'test', note: 'test', path: 'tests/unit/analysis/test_context.py', test: true },
    {
      id: 'schema',
      note: 'long',
      path: 'src/prscope/analysis/very_long_package_name/report_schema.py',
      test: false,
    },
  ],
  worst: [
    { id: 'long', note: `${longPath.length} characters`, path: longPath, test: false },
    { id: 'dots', note: 'only dots', path: '..........', test: false },
    {
      id: 'rtl',
      note: 'right-to-left names',
      path: `src/${hebrew}/${arabic}/models.py`,
      test: false,
    },
    {
      id: 'controls',
      note: 'control and bidi characters',
      path: `src/evil${cp(0x202e)}yp.exe/a\nb\t${cp(0x1b)}[31m.py`,
      test: true,
    },
    {
      id: 'markup',
      note: 'markup',
      path: 'src/<img src=x onerror=alert(1)>/&amp;.py',
      test: false,
    },
    { id: 'one', note: 'one character', path: 'a', test: false },
    { id: 'empty', note: 'empty', path: '', test: false },
  ],
};

export interface TitleItem {
  title: string;
  meta: string[];
}

export const titles: { demo: TitleItem; worst: TitleItem[] } = {
  demo: {
    title: 'Change 50edf97 … 3541022',
    meta: [
      'asparagusD/PRScope',
      'merge-base 50edf97',
      'head 3541022',
      '160 modules',
      'PRScope 0.1.0.dev0',
      'Python 3.11.9',
    ],
  },
  worst: [
    { title: '', meta: [] },
    {
      title: cp(0x1f525, 0x1f525, 0x1f680, 0x2728, 0x1f468, 0x200d, 0x1f4bb, 0x1f389).repeat(6),
      meta: ['emoji title'],
    },
    {
      title: `Refactor ${'the import resolver and every caller of it '.repeat(4)}`.trim(),
      meta: [
        'an-organisation-with-a-long-name/a-repository-with-an-even-longer-name',
        `merge-base ${'0'.repeat(40)}`,
        `head ${'f'.repeat(40)}`,
        '12,483 modules',
        'PRScope 0.1.0.dev0',
        'Python 3.15.2',
      ],
    },
    { title: `${hebrew} ${arabic} ${cp(0x202e)}gnp.exe`, meta: ['right-to-left and bidi'] },
  ],
};

/** A source line with markup, a tab and a right-to-left override: shown as text and escapes. */
export const code = `x = "<script>alert(1)</script>"	# ${cp(0x202e)}gnp.exe`;
