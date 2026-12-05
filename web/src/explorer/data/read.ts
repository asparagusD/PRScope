// The explorer's only way in to report data (ADR-0011, THREAT_MODEL T12, B5). The report sits in
// <script type="application/json" id="prscope-report">; it is read as text, parsed, then
// checked against SCHEMA before anything sees it. The result is a typed Report or a typed
// problem, never a partly trusted object.
import { check } from './check';
import { SCHEMA, SCHEMA_VERSION, type Report } from './report.gen';

export const DATA_ID = 'prscope-report';
/** A problem's detail is shown as text, so it is capped (handoff E10e: 80 characters). */
export const MAX_DETAIL = 80;
/** policy `max_report_bytes`: a UTF-16 length over it is over it in UTF-8 bytes too. */
const MAX_REPORT_CHARS = 16_000_000;
const VERSION = /^(\d{1,4})\.(\d{1,4})$/;

export type Problem =
  | { readonly kind: 'missing' }
  | { readonly kind: 'damaged'; readonly detail: string }
  | { readonly kind: 'newer-version'; readonly found: string; readonly supported: string };

export type ReadResult =
  | { readonly ok: true; readonly report: Report }
  | { readonly ok: false; readonly problem: Problem };

const damaged = (detail: string): ReadResult => ({
  ok: false,
  problem: { kind: 'damaged', detail: [...detail].slice(0, MAX_DETAIL).join('') },
});

/** (major, minor) of a well-formed version, or null. */
function versionOf(text: unknown): readonly [number, number] | null {
  const match = typeof text === 'string' ? VERSION.exec(text) : null;
  return match ? [Number(match[1]), Number(match[2])] : null;
}

/** A report made by a newer PRScope is never read, not even in part (DATA_MODEL §9). */
function isNewer(found: readonly [number, number]): boolean {
  const ours = versionOf(SCHEMA_VERSION);
  if (!ours) return false;
  return found[0] > ours[0] || (found[0] === ours[0] && found[1] > ours[1]);
}

export function checkReport(value: unknown): ReadResult {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    return damaged('the report is not a JSON object');
  }
  const found = (value as Record<string, unknown>)['schema_version'];
  const version = versionOf(found);
  if (version && isNewer(version)) {
    return {
      ok: false,
      problem: { kind: 'newer-version', found: found as string, supported: SCHEMA_VERSION },
    };
  }
  const failure = check(SCHEMA, value);
  if (failure) return damaged(`${failure.at || '/'}: ${failure.reason}`);
  const report = value as Report;
  // A rule JSON Schema cannot state (SCHEMA_GAPS) that the view depends on: edge endpoints.
  const nodes = report.graph.nodes.length;
  const bad = report.graph.edges.findIndex(([src, dst]) => src >= nodes || dst >= nodes);
  if (bad >= 0) return damaged(`/graph/edges/${bad}: names a node that is not there`);
  return { ok: true, report };
}

export function parseReport(text: string): ReadResult {
  if (text.trim() === '') return { ok: false, problem: { kind: 'missing' } };
  if (text.length > MAX_REPORT_CHARS)
    return damaged('the report is larger than any PRScope writes');
  let value: unknown;
  try {
    value = JSON.parse(text);
  } catch {
    return damaged('the report is not valid JSON');
  }
  return checkReport(value);
}

export function readEmbeddedReport(doc: Document = document): ReadResult {
  const block = doc.getElementById(DATA_ID);
  if (!(block instanceof HTMLScriptElement) || block.type !== 'application/json') {
    return { ok: false, problem: { kind: 'missing' } };
  }
  return parseReport(block.textContent ?? '');
}
