// The explorer build drops custom properties nothing in the page reads (ADR-0013's one file;
// the explorer CSS budget, ADR-0056). tokens.css stays the whole contract.
import { describe, expect, it } from 'vitest';
import { stripUnusedTokens } from './tokens';

describe('stripUnusedTokens', () => {
  it('drops a property no var() and no script names, and keeps the rest', () => {
    const css = ':root{--a:1px;--b:var(--c);--c:red;--d:2px}.x{width:var(--b)}';
    expect(stripUnusedTokens(css, '')).toBe(':root{--b:var(--c);--c:red}.x{width:var(--b)}');
  });

  it('keeps a property a script reads by name', () => {
    expect(stripUnusedTokens(':root{--row:24px;--gone:1}', "x('--row')")).toBe(':root{--row:24px}');
  });

  it('drops chains to a fixed point: a token only a dropped token uses goes too', () => {
    expect(stripUnusedTokens(':root{--p:red;--q:var(--p)}', '')).toBe(':root{}');
  });

  it('keeps the families scripts read by a built name', () => {
    const css = ':root{--duration-x:1ms;--ease-y:linear;--space-9:9px;--zz:0}';
    expect(stripUnusedTokens(css, '')).toBe(
      ':root{--duration-x:1ms;--ease-y:linear;--space-9:9px}',
    );
  });

  it('leaves a value with nested parentheses and commas whole', () => {
    const css = ':root{--f:var(--g,rgba(0,0,0,.5));--g:1;--h:x}.y{color:var(--f)}';
    expect(stripUnusedTokens(css, '')).toBe(
      ':root{--f:var(--g,rgba(0,0,0,.5));--g:1}.y{color:var(--f)}',
    );
  });
});
