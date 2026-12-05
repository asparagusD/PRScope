// report.gen.ts is generated from src/prscope/reporting/report.schema.json and committed; it
// must be exactly what the generator writes today (ADR-0011's drift rule).
import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { GENERATED, SCHEMA_PATH, render } from '../../../scripts/report-types.mjs';

describe('report.gen.ts', () => {
  it('is current with report.schema.json (run `npm run report-types` if not)', () => {
    const schema = JSON.parse(readFileSync(SCHEMA_PATH, 'utf8'));
    expect(readFileSync(GENERATED, 'utf8')).toBe(render(schema));
  });

  it('refuses a schema keyword the runtime check does not implement', () => {
    expect(() =>
      render({ type: 'object', properties: { a: { type: 'string', format: 'uri' } } }),
    ).toThrow(/format/);
  });
});
