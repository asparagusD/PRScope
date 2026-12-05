# ADR-0044 One GitHub link in the explorer, built from validated parts

Status: accepted · Date: 2026-12-05 · Chunk: C10.4 · Amends THREAT_MODEL T13

## Context
THREAT_MODEL T13 said: "Neither the explorer nor the comment ever builds a URL from a report string. The explorer links only to internal anchors by index." The C10.4 brief asks for a "view on GitHub" link in the inspector, built only from the validated repository slug, commit id and path, with every part encoded, and no link when the slug is absent. The report embedded in the explorer is hostile from B2 on. But B2 carries `explorer.html` as well as `report.json` (THREAT_MODEL §3): whoever can forge the artifact writes the whole HTML, links included. So the explorer meets hostile strings it did not write only when an honest workflow analyses a hostile pull request. In that case the slug comes from `GITHUB_REPOSITORY`, the commits from git, and the attacker controls only the paths.

## Options and tradeoffs
- **(a) No link; keep T13 absolute.** The reviewer copies the path. Gain: the simplest rule. Pay: a worse review flow, and no real safety gained against a forged artifact.
- **(b) One link from validated parts.** One function builds a `https://github.com/<owner>/<repo>/blob/<commit>/<path>` URL, and a test refuses every other way to point the browser somewhere. Gain: the review flow E02 draws. Pay: one exception to T13 that must stay narrow.
- **(c) The URL as text to copy.** Pay: the same review cost as (a), plus a URL to read.

Facts (checked 2026-12-05):
- **Schema patterns** (`report.schema.json`):
  - repository `^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$`, at most 140;
  - commit `^[0-9a-f]{40}([0-9a-f]{24})?$`;
  - the RepoPath pattern: no empty, `.` or `..` segment, no backslash, no control character.
- **Paths are repository-relative** (DATA_MODEL §1), so a blob URL resolves.
- **The CSP** (ADR-0013) has no navigation directive. A click is a user navigation, not a request made by the page, so `connect-src 'none'` and HC6 still hold.
- **GitHub serves no SHA-256 repositories**, so a 64-hex commit would only give a 404.

## Decision
(b):
- **One builder.** `web/src/explorer/link.ts` `githubFileUrl(repository, commit, path)` is the only place in `web/src` that builds an href from report data.
- **Validation:**
  - the origin is the literal `https://github.com`;
  - the slug is checked again against the schema pattern, and neither part may be `.` or `..`;
  - the commit must be 40 lower-case hex digits;
  - each path segment must be non-empty, not `.` or `..`, and free of `/`, `\` and control characters, and is passed through `encodeURIComponent`.
  - The result must parse with `new URL` to that origin, under `/<owner>/<repo>/blob/<commit>/`.
  - Any failure gives no link, never a fallback link.
- **Which commit:** `pull_request.head`; for a deleted module (a ghost node) `merge_base`, so the link points at a file that existed. With no merge-base there is no link.
- **Rendering:** the link names its repository in its words ("View in octo/repo on GitHub"), and opens in a new tab with `rel="noopener noreferrer"` and `referrerpolicy="no-referrer"`.
- **The boundary test** (`web/tests/links.test.ts`) refuses all of these in `web/src`, except the inspector's `href={inspection.link}`:
  - `href` and `xlink:href` bindings and shorthands;
  - `setAttribute('href')`;
  - `window.open`;
  - `location` assignments;
  - attribute spreads onto `<a>`.

## Because
1. Security: a hostile path cannot change the scheme, the host, the repository or the commit; it can only name a file under them.
2. Honest results: the link shows which repository it opens, and appears only when the report says which repository it is about.
3. Review flow: the reviewer reaches the file in one step (E02).

## Second opinion
The reviewer agreed with changes. All adopted:
- this ADR and T13 say the link guards hostile paths in an honest artifact, not a forged artifact (B2);
- the boundary test covers SVG hrefs, attribute writes, `window.open`, `location` and spreads, not only `href={`;
- tests cover a null merge-base, a deleted module and a 64-hex commit (no link).
The reviewer judged the "different repository" risk acceptable, since a forged artifact controls the HTML anyway, and advised against a check that only looks like protection.

## Consequences
- THREAT_MODEL T13 is amended to name this one exception.
- Any further link from report data needs its own ADR and a change to the boundary test's allow-list.

## Revisit when
GitHub serves SHA-256 repositories, or the explorer is hosted somewhere other than a downloaded file.
