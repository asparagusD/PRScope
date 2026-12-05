// The site's one sample report, web/samples/prscope-3541022.json: PRScope's own change
// 50edf97..3541022 (`python tools/dev.py samples`), read through the explorer's own contract
// (checkReport) and view (buildView). The home page and the docs' figures read it from here,
// so the whole site describes the same real report.
import raw from '../../../samples/prscope-3541022.json';
import { checkReport } from '$web/explorer/data/read';
import { buildView, type View } from '$web/explorer/data/view';

function read(): View {
  const result = checkReport(raw);
  if (!result.ok) {
    throw new Error(`site: the sample is not a valid report (${result.problem.kind})`);
  }
  return buildView(result.report);
}

/** A short commit name, as the comment and the explorer show it. A report without a
 *  merge-base (a shallow clone) is not a usable sample, so it fails the build. */
function short(sha: string | null): string {
  if (sha === null) throw new Error('site: the sample has no merge-base');
  return sha.slice(0, 7);
}

const view = read();

export const sample = {
  view,
  report: view.report,
  base: short(view.report.pull_request.merge_base),
  head: short(view.report.pull_request.head),
} as const;
