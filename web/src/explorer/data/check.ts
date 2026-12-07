// Checks a value against SCHEMA (generated from report.schema.json, ADR-0011). Returns the first
// failure as a JSON pointer and a reason, or null. Strings are measured in code points, as the
// Python validator does. Patterns are compiled once, with the `u` flag.
import type { Shape } from './shape';

export interface Failure {
  readonly at: string;
  readonly reason: string;
}

const patterns = new Map<string, RegExp>();
function matches(pattern: string, text: string): boolean {
  let regex = patterns.get(pattern);
  if (!regex) {
    regex = new RegExp(pattern, 'u');
    patterns.set(pattern, regex);
  }
  return regex.test(text);
}

function typeOk(type: string, value: unknown): boolean {
  switch (type) {
    case 'object':
      return typeof value === 'object' && value !== null && !Array.isArray(value);
    case 'array':
      return Array.isArray(value);
    case 'integer':
      return typeof value === 'number' && Number.isSafeInteger(value);
    case 'null':
      return value === null;
    default:
      return typeof value === type;
  }
}

const pointer = (at: string, key: string | number): string =>
  `${at}/${String(key).replaceAll('~', '~0').replaceAll('/', '~1')}`;

export function check(shape: Shape, value: unknown, at = ''): Failure | null {
  if (shape === true) return null;
  if (shape === false) return { at, reason: 'not allowed' };
  if (shape.anyOf) {
    return shape.anyOf.some((option) => check(option, value, at) === null)
      ? null
      : { at, reason: 'matches no allowed form' };
  }
  if (shape.type && !typeOk(shape.type, value)) return { at, reason: `not ${shape.type}` };
  if (shape.enum && !shape.enum.includes(value as string)) return { at, reason: 'unknown value' };
  if (typeof value === 'string') return checkString(shape, value, at);
  if (typeof value === 'number') {
    if (shape.minimum !== undefined && value < shape.minimum) return { at, reason: 'too small' };
    if (shape.maximum !== undefined && value > shape.maximum) return { at, reason: 'too large' };
    return null;
  }
  if (Array.isArray(value)) return checkArray(shape, value, at);
  if (typeof value === 'object' && value !== null) {
    return checkObject(shape, value as Record<string, unknown>, at);
  }
  return null;
}

function checkString(shape: Exclude<Shape, boolean>, value: string, at: string): Failure | null {
  // Code points never outnumber UTF-16 units, so only a string longer in units is counted
  // (spreading every string cost 55 ms of the 2,000-module load at 4x CPU, C13.2).
  const max = shape.maxLength;
  if (max !== undefined && value.length > max && [...value].length > max) {
    return { at, reason: `over ${max} characters` };
  }
  if (shape.pattern !== undefined && !matches(shape.pattern, value)) {
    return { at, reason: 'not in the allowed form' };
  }
  return null;
}

function checkArray(shape: Exclude<Shape, boolean>, value: unknown[], at: string): Failure | null {
  if (shape.minItems !== undefined && value.length < shape.minItems)
    return { at, reason: 'too short' };
  if (shape.maxItems !== undefined && value.length > shape.maxItems)
    return { at, reason: 'too long' };
  if (shape.uniqueItems && new Set(value.map((v) => JSON.stringify(v))).size !== value.length) {
    return { at, reason: 'has duplicates' };
  }
  const prefix = shape.prefixItems ?? [];
  for (let i = 0; i < value.length; i += 1) {
    const item = i < prefix.length ? prefix[i] : shape.items;
    const failure = item === undefined ? null : check(item, value[i], pointer(at, i));
    if (failure) return failure;
  }
  return null;
}

function checkObject(
  shape: Exclude<Shape, boolean>,
  value: Record<string, unknown>,
  at: string,
): Failure | null {
  const keys = Object.keys(value);
  if (shape.maxProperties !== undefined && keys.length > shape.maxProperties) {
    return { at, reason: 'too many fields' };
  }
  for (const name of shape.required ?? []) {
    if (!Object.hasOwn(value, name)) return { at: pointer(at, name), reason: 'missing' };
  }
  const known = shape.properties ?? {};
  for (const key of keys.sort()) {
    if (shape.propertyNames && check(shape.propertyNames, key, at)) {
      return { at: pointer(at, key), reason: 'unknown field' };
    }
    const field = Object.hasOwn(known, key) ? known[key] : shape.additionalProperties;
    if (field === undefined) continue;
    const failure =
      field === false
        ? { at: pointer(at, key), reason: 'unknown field' }
        : check(field, value[key], pointer(at, key));
    if (failure) return failure;
  }
  return null;
}
