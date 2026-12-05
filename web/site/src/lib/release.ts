// The site's one release switch. The site goes live before PRScope's first release, so while
// PRE_RELEASE is true:
// - every page carries the notice below (SiteLayout.astro);
// - every install snippet (the examples/ workflows on the home page and in the docs) shows
//   PIN_PLACEHOLDER where the action's commit pin goes, for the release to fill.
// C13.7 sets PRE_RELEASE to false when v0.1.0 is tagged and examples/ pin it.

export const PRE_RELEASE = true;

export const PRE_RELEASE_NOTICE =
  'PRScope is not released yet; the install steps below will work from v0.1.0.';

/** What an install snippet shows instead of a commit SHA before the release. */
export const PIN_PLACEHOLDER = '<v0.1.0-commit-sha>';

/** `uses: asparagusD/PRScope/actions/<name>@<sha>` and the comment after it. */
const PIN = /(asparagusD\/PRScope\/actions\/[a-z-]+)@[0-9a-f]{40}([^\n]*)/g;

/** A workflow from examples/ as the site shows it: before the release, each PRScope action
 *  pin becomes the placeholder (its comment says what fills it); after, unchanged. */
export function installSnippet(text: string, preRelease: boolean = PRE_RELEASE): string {
  if (!preRelease) return text;
  return text.replace(PIN, (_match, action: string) => `${action}@${PIN_PLACEHOLDER} # v0.1.0`);
}
