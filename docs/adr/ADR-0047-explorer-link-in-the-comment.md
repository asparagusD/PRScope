# ADR-0047 The comment names the explorer artifact only when the run has one

Status: accepted · Date: 2026-12-05 · Chunk: C10.8

## Context
C10.8 uploads the one-file explorer as `prscope-explorer-<run attempt>` from the analyze action (ADR-0013, ADR-0046), and asks the publish action to pass the run id as a flag so the comment's footer can say an interactive report is attached to that run, with a link built only from the repository slug and the numeric run id, worded the way GitHub's documentation says an artifact is opened. Honest impact (HC3): the comment never claims what it did not check. Least privilege (HC5): publish has `actions: read` and never runs or reads pull-request code. THREAT_MODEL T13: the comment builds no URL from report strings.

## Options and tradeoffs
- **(a) Flag, cross-checked, plus an artifact check.** `--run-id` must equal the verified event's run id (else exit 2); the footer appears only on github.com (default API URL) and when the attempt's artifact list has exactly one unexpired `prscope-explorer-<attempt>`, listed by name and never downloaded. Gain: the line is true when shown. Pay: one more API call. Reverse: drop the call.
- **(b) Flag only.** Gain: no call. Pay: with `explorer: false`, or an upload that failed, the comment claims an artifact that is not there.
- **(c) No flag; the event's run id directly.** Gain: one input fewer. Pay: departs from the brief; a workflow could not turn the line off.
- **(d) Upload with `archive: false`.** Gain: no unzip step. Pay: the file name becomes the artifact name (`name` is ignored), so attempts are no longer named apart; browser handling of an unzipped HTML artifact is not checked.

Facts: checked (docs.github.com, "Downloading workflow artifacts"): "In the "Artifacts" section, click the artifact you want to download."; "Read access to the repository is required to perform these steps." Checked (actions/upload-artifact README, v7): the displayed size is the zip `upload-artifact` creates; with `archive: false` "only a single file can be uploaded" and its name becomes the artifact name. Not checked in the docs read: the run URL form `https://github.com/<owner>/<repo>/actions/runs/<id>`, which appears there only inside an example `artifact-url`; it is the form GitHub's run pages use.

## Decision
(a): the footer line "Interactive report: open [workflow run N](https://github.com/<slug>/actions/runs/N), then in its Artifacts section download `prscope-explorer-A` (kept for up to 7 days), unzip it and open explorer.html in a browser." appears only under those three conditions.

## Because
1. Honest results: the line is shown only when the artifact exists for that attempt.
2. Security: the URL comes from `GITHUB_REPOSITORY` (re-checked as a slug) and integers; no report text enters it; the artifact is listed, never fetched.
3. Simplicity: the same listing call shape as the report lookup.

## Second opinion
Agree with changes. Strongest alternative: keep the check but word the line as a pointer, not a promise. (1) A 5xx on the listing would fail the whole comment for an optional line: adopted, any failed or odd answer means no line (tested with a stub client). (2) The line outlives a 7-day artifact: adopted, the wording says "kept for up to 7 days". (3) "It works offline" vouches for a file the publisher never reads: adopted, dropped; trust in the explorer rests on the analyze action and the protected-paths gate (ADR-0017), recorded below. (4) The comment now depends on API state: adopted, recorded below.

## Consequences
- The publish action passes `--run-id ${{ github.event.workflow_run.id }}`; a mismatch exits 2.
- GitHub Enterprise Server gets no link until its web host is derived and tested.
- An expired artifact leaves an old comment's line pointing at a run without it; the line says the artifact is kept for up to 7 days, and the run page shows that it expired.
- The comment depends on API state at publish time (the listing), not only on the report: the same report can render with or without the line.
- The publisher never reads the explorer. Its CSP comes from the pinned analyze action; a pull request that changes the workflow is held by the protected-paths gate (ADR-0017), so narrowing `protected-paths` weakens what the line points at.

## Revisit when
GitHub documents viewing an HTML artifact in the browser, or `archive: false` keeps a chosen artifact name.
