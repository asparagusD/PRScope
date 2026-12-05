// Generates web/src/explorer/data/report.gen.ts from src/prscope/reporting/report.schema.json
// (ADR-0011): readonly TypeScript types for the Report, and SCHEMA, the same schema as plain
// data for the runtime check in read.ts. No dependency and no generated functions, so nothing
// needs `new Function` under the explorer's CSP. A keyword the check does not implement is an
// error here, so the check can never silently skip part of the contract.
// Usage: node scripts/report-types.mjs [--check]. contract.test.ts fails when the file drifts.
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

// path.resolve, not `new URL(literal, import.meta.url)`: Vite rewrites that form under Vitest.
const HERE = dirname(fileURLToPath(import.meta.url));
export const SCHEMA_PATH = resolve(HERE, '../../src/prscope/reporting/report.schema.json');
export const GENERATED = resolve(HERE, '../src/explorer/data/report.gen.ts');

/** Keywords the runtime check implements; documentation keywords are dropped. */
const CHECKED = new Set([
  'type',
  'properties',
  'required',
  'additionalProperties',
  'items',
  'prefixItems',
  'minItems',
  'maxItems',
  'uniqueItems',
  'enum',
  'maxLength',
  'pattern',
  'minimum',
  'maximum',
  'anyOf',
  'maxProperties',
  'propertyNames',
]);
const DROPPED = new Set(['$id', '$schema', 'title', 'description']);
const SHARE_ABOVE = 40; // characters: a repeated subschema longer than this becomes a const

/** @typedef {{ [key: string]: unknown }} Node */

/** @param {unknown} value @returns {value is Node} */
const isNode = (value) => typeof value === 'object' && value !== null && !Array.isArray(value);

/** The schema without documentation keywords, keys sorted; throws on an unknown keyword.
 * @param {unknown} node @param {string} at @returns {unknown} */
function strip(node, at) {
  if (typeof node === 'boolean') return node;
  if (!isNode(node)) throw new Error(`${at}: a schema must be an object or a boolean`);
  /** @type {Node} */
  const out = {};
  for (const key of Object.keys(node).sort()) {
    if (DROPPED.has(key)) continue;
    if (!CHECKED.has(key)) throw new Error(`${at}: keyword "${key}" is not checked by read.ts`);
    const value = node[key];
    if (key === 'properties') {
      /** @type {Node} */
      const props = {};
      for (const name of Object.keys(/** @type {Node} */ (value)).sort()) {
        props[name] = strip(/** @type {Node} */ (value)[name], `${at}/${name}`);
      }
      out[key] = props;
    } else if (key === 'prefixItems' || key === 'anyOf') {
      out[key] = /** @type {unknown[]} */ (value).map((item, i) =>
        strip(item, `${at}/${key}/${i}`),
      );
    } else if (['items', 'additionalProperties', 'propertyNames'].includes(key)) {
      out[key] = strip(value, `${at}/${key}`);
    } else {
      out[key] = value;
    }
  }
  return out;
}

/** @param {unknown} node @param {string} [pad] @returns {string} */
function typeOf(node, pad = '') {
  if (node === false) return 'never';
  if (!isNode(node)) return 'unknown';
  if (Array.isArray(node['anyOf'])) return node['anyOf'].map((n) => typeOf(n, pad)).join(' | ');
  if (Array.isArray(node['enum'])) return node['enum'].map((v) => JSON.stringify(v)).join(' | ');
  switch (node['type']) {
    case 'string':
      return 'string';
    case 'integer':
      return 'number';
    case 'boolean':
      return 'boolean';
    case 'null':
      return 'null';
    case 'array': {
      if (Array.isArray(node['prefixItems'])) {
        return `readonly [${node['prefixItems'].map((n) => typeOf(n, pad)).join(', ')}]`;
      }
      const item = typeOf(node['items'], pad);
      return item.startsWith('{') ? `readonly ${item}[]` : `readonly (${item})[]`;
    }
    case 'object': {
      const props = isNode(node['properties']) ? node['properties'] : {};
      const required = new Set(/** @type {string[]} */ (node['required'] ?? []));
      const inner = `${pad}  `;
      const fields = Object.keys(props).map(
        (name) =>
          `${inner}readonly ${name}${required.has(name) ? '' : '?'}: ${typeOf(props[name], inner)};`,
      );
      const extra = node['additionalProperties'];
      if (isNode(extra)) {
        const keys = isNode(node['propertyNames'])
          ? typeOf(node['propertyNames'], inner)
          : 'string';
        // A map: mapped types cannot sit beside named fields, and no schema map has any.
        if (fields.length) throw new Error('a map with named properties has no TypeScript type');
        return `{ readonly [K in ${keys}]?: ${typeOf(extra, inner)} }`;
      }
      return ['{', ...fields, `${pad}}`].join('\n');
    }
    default:
      throw new Error(`no TypeScript type for ${JSON.stringify(node).slice(0, 80)}`);
  }
}

/** SCHEMA as a literal, with each repeated subschema hoisted into one const (in post-order,
 * so every const is declared before its first use).
 * @param {unknown} root @returns {string} */
function literal(root) {
  /** @type {Map<string, number>} */
  const seen = new Map();
  /** @param {unknown} node */
  const count = (node) => {
    if (isNode(node) || Array.isArray(node)) {
      const key = JSON.stringify(node);
      seen.set(key, (seen.get(key) ?? 0) + 1);
      for (const child of Object.values(node)) count(child);
    }
  };
  count(root);
  /** @type {Map<string, string>} */
  const names = new Map();
  /** @type {string[]} */
  const decls = [];
  /** @param {unknown} node @returns {string} */
  const emit = (node) => {
    if (!isNode(node) && !Array.isArray(node)) return JSON.stringify(node);
    const key = JSON.stringify(node);
    const known = names.get(key);
    if (known) return known;
    const body = Array.isArray(node)
      ? `[${node.map(emit).join(', ')}]`
      : `{ ${Object.entries(node)
          .map(([k, v]) => `${JSON.stringify(k)}: ${emit(v)}`)
          .join(', ')} }`;
    // Only subschemas (objects) are hoisted: an array here is an enum list or an anyOf.
    const shared = isNode(node) && node !== root && key.length > SHARE_ABOVE;
    if (!shared || (seen.get(key) ?? 0) < 2) return body;
    const name = `S${names.size}`;
    names.set(key, name);
    decls.push(`const ${name}: Shape = ${body};`);
    return name;
  };
  const top = emit(root);
  return [...decls, `export const SCHEMA: Shape = ${top};`].join('\n');
}

/** The generated file for `schema`. @param {unknown} schema @returns {string} */
export function render(schema) {
  const stripped = strip(schema, '');
  const version =
    isNode(schema) && isNode(schema['properties'])
      ? /** @type {Node} */ (schema['properties']['schema_version'])?.['enum']
      : undefined;
  const lines = [
    '// Generated by web/scripts/report-types.mjs from src/prscope/reporting/report.schema.json.',
    '// Do not edit: run `npm run report-types` (contract.test.ts fails when this file drifts).',
    // Split so the repo-graph scanner does not read this text as the script's own import.
    ['import type { Shape }', "from './shape';"].join(' '),
    '',
    `export const SCHEMA_VERSION = ${JSON.stringify(Array.isArray(version) ? version[0] : null)};`,
    '',
    `export type Report = ${typeOf(stripped)};`,
    '',
    literal(stripped),
    '',
  ];
  return lines.join('\n');
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  const text = render(JSON.parse(readFileSync(SCHEMA_PATH, 'utf8')));
  if (process.argv[2] === '--check') {
    const same = readFileSync(GENERATED, 'utf8') === text;
    console.log(same ? 'report types OK' : 'report types STALE: run npm run report-types');
    process.exit(same ? 0 : 1);
  }
  writeFileSync(GENERATED, text);
  console.log(`wrote ${GENERATED}`);
}
