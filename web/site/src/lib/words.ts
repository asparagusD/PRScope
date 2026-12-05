// Small wording helpers for the site's copy. Numbers stay numbers (design-language "Copy");
// only a hop's distance is said as a word, as the handoff writes it ("29 at one hop").

const WORDS = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine'];

/** A hop distance as a word up to nine, then as digits. */
export function hopWord(hops: number): string {
  return WORDS[hops] ?? String(hops);
}

/** "29 at one hop, 5 at two, 3 at three": the first names the unit, the rest do not. */
export function hopCounts(byHop: readonly { hops: number; count: number }[]): string {
  return byHop
    .map(({ hops, count }, i) =>
      i === 0
        ? `${count} at ${hopWord(hops)} ${hops === 1 ? 'hop' : 'hops'}`
        : `${count} at ${hopWord(hops)}`,
    )
    .join(', ');
}

/** A path split for display: the directory (quiet) and the file name. */
export function splitPath(path: string): { dir: string; name: string } {
  const at = path.lastIndexOf('/');
  return at < 0
    ? { dir: '', name: path }
    : { dir: path.slice(0, at + 1), name: path.slice(at + 1) };
}
