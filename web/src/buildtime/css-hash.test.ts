// Short scoped-class hashes (ADR-0045) with a collision guard: two different stylesheets that
// would share a class fail the build instead of leaking styles into each other.
import { describe, expect, it } from 'vitest';
import { shortCssHash } from './css-hash';

const fake = (out: string) => () => out;

describe('shortCssHash', () => {
  it('prefixes "s" and keeps the first n characters', () => {
    expect(shortCssHash(3)({ hash: fake('abcdef'), css: '.a{}' })).toBe('sabc');
  });

  it('gives the same class to the same stylesheet twice (server and client builds)', () => {
    const h = shortCssHash(3);
    h({ hash: fake('abcdef'), css: '.a{}' });
    expect(h({ hash: fake('abcdef'), css: '.a{}' })).toBe('sabc');
  });

  it('fails on two different stylesheets with the same short hash', () => {
    const h = shortCssHash(3);
    h({ hash: fake('abcdef'), css: '.a{}' });
    expect(() => h({ hash: fake('abcxyz'), css: '.b{}' })).toThrow(/sabc/);
  });
});
