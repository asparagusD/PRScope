// Build-time only: drops custom-property declarations that nothing in the finished explorer
// reads, so the page carries only the tokens it uses (ADR-0056's CSS budget). A token is read
// if a var() in the CSS or a string in the scripts names it, or its family is read by a built
// name (motion/tokens.ts: --duration-*, --ease-*; position.ts: --space-*). Deterministic.
const KEPT = /^--(duration|ease|space)-/;
const DECLARATION = /(?<=[{;])(--[\w-]+):[^;{}]*;?/g;

export function stripUnusedTokens(css: string, scripts: string): string {
  for (;;) {
    const used = new Set(css.match(/var\(--[\w-]+/g)?.map((v) => v.slice(4)));
    const next = css
      .replace(DECLARATION, (all, name: string) =>
        used.has(name) || KEPT.test(name) || scripts.includes(name) ? all : '',
      )
      .replace(/;}/g, '}');
    if (next === css) return next;
    css = next;
  }
}
