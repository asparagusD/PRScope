// Build-time only: Svelte's cssHash option (ADR-0045). "s" and the first `n` characters of
// Svelte's own hash of the component's CSS; a second, different stylesheet on the same class
// fails the build, so a short hash never shares styles silently.
export function shortCssHash(n: number) {
  const seen = new Map<string, string>();
  return ({ hash, css }: { hash: (input: string) => string; css: string }): string => {
    const name = `s${hash(css).slice(0, n)}`;
    const before = seen.get(name);
    if (before !== undefined && before !== css)
      throw new Error(`cssHash collision on ${name}: lengthen the hash (ADR-0045)`);
    seen.set(name, css);
    return name;
  };
}
