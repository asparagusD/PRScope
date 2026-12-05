// The mark grammar's vocabulary (DESIGN.md, honest-impact): four bases, weakest last.
// A mark never draws without a basis; nothing here ever picks one by default.

export const BASES = ['confirmed', 'conditional', 'heuristic', 'not-analysed'] as const;
export type Basis = (typeof BASES)[number];

/** The word that travels with every mark (handoff C01 "Data marks"). */
export const BASIS_WORD: Readonly<Record<Basis, string>> = {
  confirmed: 'Confirmed',
  conditional: 'Conditional',
  heuristic: 'Heuristic',
  'not-analysed': 'Not analysed',
};

/** The Key's longer phrases (C01 "The key"). */
export const BASIS_KEY_PHRASE: Readonly<Record<Basis, string>> = {
  confirmed: 'Confirmed import',
  conditional: 'Conditional import',
  heuristic: 'Heuristic (not an import)',
  'not-analysed': 'Not analysed',
};

export function isBasis(value: unknown): value is Basis {
  return typeof value === 'string' && (BASES as readonly string[]).includes(value);
}

/** No basis, no render (honest-impact 2): fail loudly instead of drawing a default. */
export function requireBasis(value: unknown, where: string): Basis {
  if (!isBasis(value)) {
    throw new Error(`${where}: a mark needs a basis (${BASES.join(', ')}), got ${String(value)}`);
  }
  return value;
}

export type NodeKind = 'source' | 'test';
export type Level = 'low' | 'medium' | 'high';
export const LEVELS: readonly Level[] = ['low', 'medium', 'high'];
export const LEVEL_WORD: Readonly<Record<Level, string>> = {
  low: 'Low',
  medium: 'Medium',
  high: 'High',
};
