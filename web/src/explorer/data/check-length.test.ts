// The length rule and the count formatter keep their meaning after the C13.2 speed-ups: a
// maxLength counts code points (as report_schema.py does), and counts print in en-US digits.
import { describe, expect, it } from 'vitest';
import { plural } from '$web/ui/text';
import { check } from './check';

describe('maxLength counts code points', () => {
  const shape = { type: 'string', maxLength: 4 } as const;

  it('accepts four astral characters, eight UTF-16 units', () => {
    expect(check(shape, '😀😀😀😀')).toBeNull();
  });

  it('refuses five code points, and five plain characters', () => {
    expect(check(shape, '😀😀😀😀😀')?.reason).toBe('over 4 characters');
    expect(check(shape, 'abcde')?.reason).toBe('over 4 characters');
  });

  it('accepts a string at the limit and an empty one', () => {
    expect(check(shape, 'abcd')).toBeNull();
    expect(check(shape, '')).toBeNull();
  });
});

describe('plural', () => {
  it('prints counts as toLocaleString("en-US") does', () => {
    for (const n of [0, 1, 2, 999, 1000, 1234567, 20000]) {
      expect(plural(n, 'module', 'modules')).toBe(
        `${n.toLocaleString('en-US')} ${n === 1 ? 'module' : 'modules'}`,
      );
    }
  });
});
