// The one URL the explorer builds from report data (ADR-0044, amending THREAT_MODEL T13): a
// GitHub blob link from the repository slug, a 40-hex commit and a repository path. Every part
// is checked again here (the schema checked them once), the path is encoded segment by segment,
// and the result must parse to github.com under that repository and commit. Any doubt gives no
// link. This guards an honest artifact against hostile paths; a forged artifact controls its
// whole HTML anyway (THREAT_MODEL B2), so nothing here pretends to stop that.

const ORIGIN = 'https://github.com';
const SLUG = /^([A-Za-z0-9._-]+)\/([A-Za-z0-9._-]+)$/;
/** SHA-1 only: GitHub serves no SHA-256 repositories, so a 64-hex id gives no link. */
const COMMIT = /^[0-9a-f]{40}$/;
// eslint-disable-next-line no-control-regex -- refusing control characters is the point
const SEGMENT = /^[^/\\\u0000-\u001f]+$/u;

export function githubFileUrl(
  repository: string | null | undefined,
  commit: string | null | undefined,
  path: string,
): string | null {
  const slug = repository ? SLUG.exec(repository) : null;
  if (!slug || !commit || !COMMIT.test(commit)) return null;
  const [, owner, repo] = slug;
  if (!owner || !repo || ['.', '..'].includes(owner) || ['.', '..'].includes(repo)) return null;
  const segments = path.split('/');
  if (!segments.every((s) => SEGMENT.test(s) && s !== '.' && s !== '..')) return null;
  const base = `/${owner}/${repo}/blob/${commit}/`;
  const url = `${ORIGIN}${base}${segments.map(encodeURIComponent).join('/')}`;
  try {
    const parsed = new URL(url);
    if (parsed.origin !== ORIGIN || !parsed.pathname.startsWith(base)) return null;
  } catch {
    return null;
  }
  return url;
}
