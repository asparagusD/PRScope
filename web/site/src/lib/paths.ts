// Every internal link and asset on the site goes through here, so the site works under its
// GitHub Pages path (astro.config.mjs `base`) and at the root of a local preview alike.

/** The configured base with exactly one trailing slash: "/PRScope/" (or "/" with no base). */
export const BASE = `${import.meta.env.BASE_URL.replace(/\/+$/, '')}/`;

/** A site path ("docs/", "" for the home page) as a link under the base. A leading slash
 *  is dropped, so `href('/docs/')` and `href('docs/')` agree. */
export function href(path: string): string {
  return `${BASE}${path.replace(/^\/+/, '')}`;
}

/** The repository on GitHub: the only outside address the site links to (a link, never a
 *  request). */
export const REPOSITORY = 'https://github.com/asparagusD/PRScope';

/** A file in the repository at its default branch, for "Full file" links. */
export function repositoryFile(path: string): string {
  return `${REPOSITORY}/blob/main/${path.replace(/^\/+/, '')}`;
}
