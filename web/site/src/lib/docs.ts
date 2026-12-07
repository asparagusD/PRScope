// The documentation's structure and the build-time treatment of its rendered Markdown.
//
// Pages are Markdown (src/content/docs); Astro renders them at build time with Prism
// classes on code. This module then:
// - orders pages into sections, with previous and next;
// - splits the HTML at figure slots, so a page can embed a real component that is rendered
//   at build time (the Key, the configuration table, a workflow file);
// - gives each code block a header with its language and a Copy button (shown only when
//   JavaScript runs, scripts/copy-code.ts);
// - turns a quote that starts with "Note:" or "Warning:" into a callout.
// Raw HTML in a page's Markdown is refused before it gets here (docs.test.ts): the only
// markup is what the Markdown renderer itself writes.

export const SECTIONS = ['Getting started', 'Understanding a report', 'Reference'] as const;
export type Section = (typeof SECTIONS)[number];

export interface DocMeta {
  readonly id: string;
  readonly title: string;
  readonly order: number;
  readonly summary: string;
  readonly section: Section;
}

export interface NavSection {
  readonly name: Section;
  readonly pages: readonly DocMeta[];
}

/** Pages by section, in the order the schema's `order` gives; empty sections left out. */
export function navigation(pages: readonly DocMeta[]): NavSection[] {
  const orders = new Set<number>();
  for (const page of pages) {
    if (orders.has(page.order)) throw new Error(`docs: two pages have order ${page.order}`);
    orders.add(page.order);
  }
  const sorted = [...pages].sort((a, b) => a.order - b.order);
  return SECTIONS.map((name) => ({ name, pages: sorted.filter((p) => p.section === name) })).filter(
    (s) => s.pages.length > 0,
  );
}

/** The pages before and after one, in reading order across sections. */
export function neighbours(
  pages: readonly DocMeta[],
  id: string,
): { previous: DocMeta | null; next: DocMeta | null } {
  const order = navigation(pages).flatMap((s) => s.pages);
  const at = order.findIndex((p) => p.id === id);
  return { previous: order[at - 1] ?? null, next: order[at + 1] ?? null };
}

/** The figures a page may embed: `[[figure:name]]` or `[[figure:workflow:path]]`, alone on a
 *  line. Each is rendered by the docs route from real data at build time. */
export const FIGURES = [
  'config',
  'config-fixed',
  'cli',
  'key',
  'workflow',
  'limitations',
  'pipeline',
  'factors',
  'levels',
  'statement',
] as const;
export type FigureName = (typeof FIGURES)[number];

export type Part =
  | { readonly kind: 'html'; readonly html: string }
  | { readonly kind: 'figure'; readonly name: FigureName; readonly arg: string | null };

const FIGURE_SLOT = /<p>\[\[figure:([a-z-]+)(?::([^\]<>"]+))?\]\]<\/p>/g;

/** The page's HTML cut at its figure slots. An unknown figure name fails the build. */
export function splitFigures(html: string): Part[] {
  const parts: Part[] = [];
  let at = 0;
  for (const match of html.matchAll(FIGURE_SLOT)) {
    const name = match[1] as FigureName;
    if (!FIGURES.includes(name)) throw new Error(`docs: unknown figure "${match[1]}"`);
    parts.push({ kind: 'html', html: html.slice(at, match.index) });
    parts.push({ kind: 'figure', name, arg: match[2] ?? null });
    at = match.index + match[0].length;
  }
  parts.push({ kind: 'html', html: html.slice(at) });
  return parts.filter((p) => p.kind === 'figure' || p.html.trim() !== '');
}

/** Words for a Prism language class, as the code block's header shows it. */
const LANGUAGES: Readonly<Record<string, string>> = {
  bash: 'shell',
  sh: 'shell',
  shell: 'shell',
  toml: 'TOML',
  yaml: 'YAML',
  json: 'JSON',
  text: 'text',
  plaintext: 'text',
  python: 'Python',
};

/** Each `<pre class="language-x">` wrapped with a header: its language and a Copy button
 *  that stays hidden until scripts/copy-code.ts runs. */
export function wrapCode(html: string): string {
  let n = 0;
  return html.replace(
    /<pre class="language-([a-z]+)"[^>]*>[\s\S]*?<\/pre>/g,
    (pre, lang: string) => {
      n += 1;
      const label = LANGUAGES[lang] ?? lang;
      return (
        `<div class="code-sample">` +
        `<div class="code-head"><span class="code-lang">${label}</span>` +
        `<button type="button" class="copy-code" data-copy="${n}" hidden>Copy` +
        `<span class="visually-hidden"> the ${label} sample</span></button>` +
        `<span class="copy-status" role="status"></span></div>` +
        pre.replace('<pre ', `<pre tabindex="0" data-code="${n}" `) +
        `</div>`
      );
    },
  );
}

/** A quote whose first words are "Note:" or "Warning:" (bold), as a callout. Other quotes
 *  stay quotes. Quotes in the docs are never nested. */
// The callout icons, S02's 1 px family (web/src/ui/Icon.svelte's info and warning paths):
// the icon hangs in its own column and the words follow it.
const CALLOUT_ICONS = {
  note: '<circle cx="8" cy="8" r="5.5"/><path d="M8.5 7.5v4M8.5 5.5v.5"/>',
  warning: '<path d="M8 2.5l6 11H2z"/><path d="M8.5 6.5v3.5M8.5 11.5v.5"/>',
} as const;

/** The callout's icon, as S02 draws it beside a note. */
export function calloutIcon(kind: keyof typeof CALLOUT_ICONS): string {
  return `<svg class="callout-icon" width="18" height="18" viewBox="0 0 16 16" aria-hidden="true" focusable="false">${CALLOUT_ICONS[kind]}</svg>`;
}

export function callouts(html: string): string {
  return html.replace(
    /<blockquote>\s*<p><strong>(Note|Warning):<\/strong>([\s\S]*?)<\/blockquote>/g,
    (_all, kind: string, rest: string) => {
      const name = kind.toLowerCase() as keyof typeof CALLOUT_ICONS;
      return `<aside class="callout" data-kind="${name}">${calloutIcon(name)}<div><p><strong>${kind}:</strong>${rest}</div></aside>`;
    },
  );
}

/** The page's HTML after every treatment, cut at its figures. */
export function docParts(html: string): Part[] {
  return splitFigures(callouts(wrapCode(html)));
}
