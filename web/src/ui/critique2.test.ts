// @vitest-environment node
// Regression checks for the fixes from docs/design/CRITIQUE-2.md (C12.8), read from component
// source where jsdom cannot render the state; the shots harness shows each one in Chrome.
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, test } from 'vitest';
import { contrast, resolve, theme } from '../../tests/support/tokens';

const read = (path: string) => readFileSync(fileURLToPath(new URL(path, import.meta.url)), 'utf8');
const style = (file: string) => /<style>([\s\S]*)<\/style>/.exec(read(`./${file}`))?.[1] ?? '';
/** The declarations of the first rule whose selector is exactly `selector`. */
const rule = (css: string, selector: string) => {
  const at = css.indexOf(`${selector} {`);
  return at < 0 ? '' : css.slice(at, css.indexOf('}', at));
};

describe('finding 12: a ghost button has no edge', () => {
  test("Night's raised highlight never floats over a ghost button's label", () => {
    expect(rule(style('Button.svelte'), '.ghost')).toContain('box-shadow: none');
  });
});

describe('finding 13: disabled text is ink4, apart from secondary text', () => {
  test.each(['day', 'night'] as const)(
    'it is not the secondary ink, and still 3:1 (%s)',
    (name) => {
      const props = theme(name);
      const disabled = resolve(props, '--control-disabled-text');
      expect(disabled).toBe(resolve(props, '--p-ink4'));
      expect(disabled).not.toBe(resolve(props, '--text-secondary'));
      // WCAG exempts disabled text; it stays readable on the ground and the disabled fill.
      for (const ground of ['--surface', '--control-disabled-fill'])
        expect(contrast(disabled, resolve(props, ground))).toBeGreaterThanOrEqual(3);
    },
  );
});

describe('finding 14: a ghost button at a column edge lines up with the text above', () => {
  test('hang pulls the padding and the hairline border outside the column', () => {
    const css = style('Button.svelte');
    expect(rule(css, '.button')).toContain('padding: 0 var(--space-12)');
    expect(rule(css, '.hang')).toContain(
      'margin-inline-start: calc((var(--space-12) + var(--border-hairline)) * -1)',
    );
  });
  test.each([['../explorer/FindingsPanel.svelte', 'Show <PathLabel']])(
    '%s hangs its "%s" button',
    (file, words) => {
      const source = read(file);
      const at = source.indexOf(words);
      expect(source.lastIndexOf('<Button', at)).toBeGreaterThan(-1);
      expect(source.slice(source.lastIndexOf('<Button', at), at)).toMatch(/\bhang\b/);
    },
  );
  test('"Explain the score" is an underlined link, as E01', () => {
    const source = read('../explorer/ScorePanel.svelte');
    expect(source).toMatch(/class="explain"[\s\S]{0,120}Explain the score/);
    expect(rule(style('../explorer/ScorePanel.svelte'), '.explain')).toContain(
      'text-decoration: underline',
    );
  });
  test('"Full key" ends the Key note as an inline link, as E08a', () => {
    const source = read('../explorer/Explorer.svelte');
    const note = source.slice(source.indexOf('<p class="key-note">'));
    expect(note.slice(0, note.indexOf('</p>'))).toMatch(/class="key-link"[\s\S]*Full key/);
  });
});

describe('finding 5: inspector paths middle-truncate, never hard-clip', () => {
  const source = read('../explorer/Inspector.svelte');
  test('the legs and the origin row fit their paths to the column', () => {
    expect(source).toContain('<PathLabel path={leg.importer} fit />');
    expect(source).toContain('<PathLabel path={inspection.origin.path} fit />');
  });
  test('the path shrinks and the line number does not', () => {
    const css = style('../explorer/Inspector.svelte');
    expect(rule(css, '.where :global(.path-label)')).toContain('min-inline-size: 0');
    expect(rule(css, '.line')).toContain('flex: none');
  });
});

describe('finding 6: the score dialog opens at its top, wide enough for its table', () => {
  test('a reading dialog is wider and focuses its title, not the last button', () => {
    const source = read('./Dialog.svelte');
    expect(rule(style('Dialog.svelte'), '.reading')).toContain('calc(var(--space-96) * 6)');
    expect(source).toContain("reading ? node.querySelector<HTMLElement>('.title') : null");
    expect(source).toMatch(/heading\.tabIndex = -1;\s*heading\.focus\(\);\s*node\.scrollTop = 0;/);
  });
  test('the score explained is a reading dialog, titled as E06', () => {
    expect(read('../explorer/ScorePanel.svelte')).toMatch(
      /<Dialog[^>]*title="Potential change impact"[^>]*reading>/,
    );
  });
  test('E06 (G7): one title, the 64 px numeral, and Close at the top beside the title', () => {
    const panel = style('../explorer/ScorePanel.svelte');
    expect(rule(panel, '.full .title')).toContain('display: none');
    expect(rule(panel, '.full .number')).toContain('var(--type-display-size)');
    const dialog = style('Dialog.svelte');
    expect(rule(dialog, '.reading[open]')).toContain('grid-template-columns: minmax(0, 1fr) auto');
    expect(rule(dialog, '.reading .actions')).toMatch(/grid-row: 1;\s*grid-column: 2;/);
  });
});

describe('finding 10: the phone list fits the screen, and a scrolling tab strip says so', () => {
  const css = style('../explorer/ListTable.svelte');
  test('below 600 px of list the table drops its 600 px floor; below 480 px, Via and Origin', () => {
    expect(rule(css, '.scroller')).toContain('container-type: inline-size');
    const query = css.slice(css.indexOf('@container (max-width: 599px)'));
    expect(query).toMatch(/table \{\s*min-inline-size: 0;/);
    expect(css.slice(css.indexOf('@container (max-width: 479px)'))).toMatch(
      /\.col\.via,\s*\.cell\.via,\s*\.col\.origin,\s*\.cell\.origin \{\s*display: none;/,
    );
    // After the column widths, or the 34 % path column would win.
    expect(css.indexOf('@container')).toBeGreaterThan(css.indexOf('.col.path {'));
  });
  test('the tab strip shades an edge with more tabs beyond it', () => {
    const list = rule(style('Tabs.svelte'), '.list');
    expect(list).toContain('no-repeat local');
    expect(list).toContain('linear-gradient(to left, var(--mark-dimmed), transparent)');
  });
});

describe('finding 11: the demo comment preview is styled as prose', () => {
  const page = read('../../site/src/pages/demo/[...sample].astro');
  const prose = read('../../site/src/styles/prose.css');
  test('the demo page loads the prose sheet its comment frame names', () => {
    expect(page).toContain('class="comment-frame prose"');
    expect(page).toContain("import '../../styles/prose.css';");
  });
  test('h4 is never smaller than the text, and sub and sup keep the 12 px floor', () => {
    expect(rule(prose, '.prose h4')).toContain('var(--type-read-size)');
    expect(rule(prose, '.prose :is(sub, sup)')).toContain('var(--type-micro-size)');
  });
});

describe('finding 15: running text sets about 75 characters, with no stranded last word', () => {
  test('the measure is 30 times the reading size, not a count of zeros', () => {
    const tokens = read('../styles/tokens.css');
    expect(tokens).toContain('--type-read-measure: calc(var(--type-read-size) * 30);');
    expect(tokens).not.toMatch(/--type-read-measure: \d+ch/);
  });
  test('site prose wraps pretty', () => {
    expect(read('../../site/src/styles/site.css')).toMatch(
      /:is\(main, \.pre-release\) :is\(p, li, dd, figcaption, blockquote\) \{\s*text-wrap: pretty;/,
    );
  });
});

describe('finding 16: the phone sample picker is one full-width column', () => {
  test('below 600 px the samples list is a one-column grid across the width', () => {
    const page = style('../../site/src/pages/demo/[...sample].astro');
    const query = page.slice(page.indexOf('@media (max-width: 599px)'));
    expect(query).toMatch(/\.samples ul \{\s*display: grid;\s*inline-size: 100%;/);
  });
});

describe('finding 17: sentences are lettered, data is mono', () => {
  test.each(['../explorer/ListView.svelte', '../explorer/Explorer.svelte'])(
    '%s sets its lede in the lettering face at small size',
    (file) => {
      const lede = rule(style(file), '.lede');
      expect(lede).toContain('var(--font-lettering)');
      expect(lede).toContain('var(--type-small-size)');
    },
  );
});

describe('findings 18 and 19: plain explorer words, one word for one count', () => {
  test("the Changed tab says it counts files, not the plot's changed Python files", () => {
    expect(read('../explorer/list.ts')).toContain("changed: 'Changed files',");
  });
  test('the related tests are named as the handoff names them, in plain sentences', () => {
    const tests = read('../explorer/TestsPanel.svelte');
    expect(tests).toContain('aria-label="Related tests"');
    expect(tests).toContain('no importing test:');
    expect(tests).toContain('Every changed module has a test that imports it.');
    expect(tests).not.toContain('is without a test file');
  });
  test('the bases line says what is shown, and every count in the caption stays whole', () => {
    const explorer = read('../explorer/Explorer.svelte');
    expect(explorer).toContain('`All ${BASES.length} bases shown`');
    expect(explorer).toContain("report.stats.modules.toLocaleString('en-US')");
    expect(rule(style('../explorer/Explorer.svelte'), '.caption .part')).toContain(
      'white-space: nowrap',
    );
    // The breaks sit in the separator's spaces; Svelte trims them inside an element, so the
    // separator is a string, or a phone page scrolls sideways (shots smoke at 390).
    expect(explorer).toContain("const SEP = ' · ';");
    expect(explorer).toContain('{#if i > 0}{SEP}{/if}<span class="part">');
  });
});

describe("finding 3: a leg never crosses the change caption's count", () => {
  const plot = read('../plot/Plot.svelte');
  test('the caption is knocked out of the legs and drawn under the badges', () => {
    const caption = plot.indexOf('class="knockout"');
    expect(caption).toBeGreaterThan(plot.indexOf('<g class="course-lines"'));
    expect(caption).toBeLessThan(plot.indexOf('<g class="course-labels"'));
    expect(rule(style('../plot/Plot.svelte'), '.disc,\n  .knockout')).toContain('var(--surface)');
  });
});

describe('finding 48: at 1440 the plot and the score stay in view', () => {
  test('the wide layout keeps its middle and right columns sticky', () => {
    const css = style('../explorer/Explorer.svelte');
    expect(rule(css, '.wide .main,\n  .wide .side')).toContain('position: sticky');
    expect(css).toMatch(/\n {2}\.wide \.side \{[^}]*overflow-y: auto;/);
  });
});

describe("finding 24: a segment's focus ring never lies on its group's frame", () => {
  const css = style('SegmentedControl.svelte');
  test('the ring is inset, and drawn in the ground colour on the pressed segment', () => {
    expect(rule(css, '.segment:focus-visible')).toContain(
      'outline-offset: calc(-1 * (var(--focus-width) + var(--space-2)))',
    );
    expect(rule(css, ".segment[aria-pressed='true']:focus-visible")).toContain(
      'var(--control-on-text)',
    );
  });
});

describe('finding 21: only the embedded faces are drawn', () => {
  test('no faux bold or slant, and mono emphasis stops at the embedded 500', () => {
    const base = read('../styles/base.css');
    expect(base).toContain('font-synthesis: none;');
    expect(base).toMatch(
      /:is\(h1, h2, h3, h4, h5, h6, b, strong, th\) :is\(code, kbd, samp\) \{\s*font-weight: var\(--weight-medium\);/,
    );
  });
  test("the Key's slanted sample is set in mono, the face that has an italic", () => {
    const test = rule(style('marks/Key.svelte'), '.test');
    expect(test).toContain('var(--font-data)');
    expect(test).toContain('font-style: italic');
  });
});

describe('finding 23: the home steps letter tests as tests and number legs by hop', () => {
  const page = read('../../site/src/pages/index.astro');
  test('step 1 sets changed tests with the square, the slant and the word "test"', () => {
    expect(page).toContain('<NodeMark kind="test" basis={null} changed size={8} box={12} />');
    expect(page).toContain('<span class="word">test</span>');
    expect(rule(style('../../site/src/pages/index.astro'), '.changed-files .test .path')).toContain(
      'font-style: italic',
    );
  });
  test('step 3 lists the legs by hop, so the numbers are the badges', () => {
    expect(page).toContain(
      'const legsByHop = [...legs].sort((a, b) => (a.hop ?? 0) - (b.hop ?? 0));',
    );
    expect(page).toContain('<li value={leg.hop ?? undefined}>');
  });
});

describe('finding 22: the hero snippet shows its whole pin line', () => {
  test('the hero excerpt wraps, each continuation hung past the deepest indent', () => {
    expect(read('../../site/src/pages/index.astro')).toMatch(
      /<CodeBlock[^>]*key="hero"\s+wrap\s*\/>/,
    );
    const block = rule(style('../../site/src/components/CodeBlock.astro'), '.wrap :global(code)');
    expect(block).toContain('white-space: pre-wrap');
    expect(block).toContain('text-indent: -8ch');
  });
});

describe('finding 26: the film never parts the install steps from their files', () => {
  test('the film is its own section, before Install, and Install holds no film', () => {
    const page = read('../../site/src/pages/index.astro');
    const film = page.indexOf('<section class="film"');
    const install = page.indexOf('<section class="install"');
    expect(film).toBeGreaterThan(page.indexOf('<section class="limits"'));
    expect(film).toBeLessThan(install);
    expect(page.indexOf('<ReviewFilm />', install)).toBe(-1);
  });
});

describe('finding 20: site copy says no more than it can', () => {
  test('the film says "potential change impact", never "verdict"', () => {
    const film = read('../../site/src/components/ReviewFilm.astro');
    expect(film).toContain('its potential change impact');
    expect(film).not.toMatch(/verdict/);
  });
  test('the notice, the security heading and the docs drop the overclaims and the jargon', () => {
    expect(read('../../site/src/lib/release.ts')).toContain('the install steps work from v0.1.0.');
    expect(read('../../site/src/content/docs/security.md')).toContain(
      '## Hostile names are escaped',
    );
    expect(read('../../site/src/content/docs/cli.md')).not.toMatch(/blast radius/i);
    expect(read('../../site/src/components/docs/PipelineDiagram.astro')).not.toMatch(
      /Blast radius/,
    );
  });
});

describe('finding 25: configuration tables name the key row and break defaults at separators', () => {
  test('a Key header row, and defaults split after "_", "," and "="', () => {
    const table = read('../../site/src/components/docs/ConfigTable.astro');
    expect(table).toMatch(/<th scope="colgroup" colspan="3">\s*Key\s*<\/th>/);
    expect(table).toContain('text.split(/(?<=[_,=])/)');
    expect(rule(read('../../site/src/styles/prose.css'), '.config-table code.breakable')).toContain(
      'overflow-wrap: break-word',
    );
  });
});
