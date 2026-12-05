// The one link the explorer builds from report data (ADR-0044): a GitHub blob URL from the
// validated repository slug, a 40-hex commit and a repository path, every part encoded. Any
// doubt gives no link at all, never a fallback.
import { describe, expect, it } from 'vitest';
import { githubFileUrl } from './link';

const SHA = 'a'.repeat(40);

describe('githubFileUrl', () => {
  it('builds the blob URL with each path segment encoded', () => {
    expect(githubFileUrl('octo/repo', SHA, 'src/app/users.py')).toBe(
      `https://github.com/octo/repo/blob/${SHA}/src/app/users.py`,
    );
  });

  it.each([
    ['a b/#x?.py', 'a%20b/%23x%3F.py'],
    ['<script>/x.py', '%3Cscript%3E/x.py'],
    ['café/naïve.py', 'caf%C3%A9/na%C3%AFve.py'],
    ['%2e%2e/x.py', '%252e%252e/x.py'],
    ['javascript:alert(1).py', 'javascript%3Aalert(1).py'],
  ])('encodes the hostile path %j, keeping it under the repository', (path, encoded) => {
    const url = githubFileUrl('octo/repo', SHA, path);
    expect(url).toBe(`https://github.com/octo/repo/blob/${SHA}/${encoded}`);
    expect(new URL(url as string).origin).toBe('https://github.com');
  });

  it.each([
    ['no repository', null, SHA, 'a.py'],
    ['a dot-dot owner', '../repo', SHA, 'a.py'],
    ['a dot repository', 'octo/.', SHA, 'a.py'],
    ['a slug with a slash too many', 'octo/repo/x', SHA, 'a.py'],
    ['a slug with a scheme', 'https://evil', SHA, 'a.py'],
    ['no commit', 'octo/repo', null, 'a.py'],
    ['a short commit', 'octo/repo', 'abc1234', 'a.py'],
    ['a SHA-256 commit (GitHub does not serve them)', 'octo/repo', 'b'.repeat(64), 'a.py'],
    ['an upper-case commit', 'octo/repo', 'A'.repeat(40), 'a.py'],
    ['a parent segment', 'octo/repo', SHA, 'src/../x.py'],
    ['a dot segment', 'octo/repo', SHA, './x.py'],
    ['an empty segment', 'octo/repo', SHA, 'src//x.py'],
    ['a leading slash', 'octo/repo', SHA, '/etc/passwd'],
    ['a backslash', 'octo/repo', SHA, 'src\\x.py'],
    ['a control character', 'octo/repo', SHA, 'a\nb.py'],
  ])('gives no link for %s', (_, repository, commit, path) => {
    expect(githubFileUrl(repository, commit, path)).toBeNull();
  });
});
