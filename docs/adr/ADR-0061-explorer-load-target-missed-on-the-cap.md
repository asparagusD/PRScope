# ADR-0061 The explorer's load target stands; v0.1.0 misses it on the 2,000-module cap

Status: accepted · Date: 2026-12-07 · Chunk: C13.2 · Keeps ARCHITECTURE §9 and TEST_STRATEGY §6's target; corrects their fixture

## Context
TEST_STRATEGY §6: "Explorer usable < 1 s after load", measured as time to first interaction at 4× CPU, median of 5; "if a target is missed … either the code changes or an ADR changes the target". "Usable" is measured here as the end of the startup long task, when the main thread can take input. The fixture it names, `hub-900`, was never built (searched web/, tools/, tests/). Measured with chrome-devtools (headless Chrome, AMD Ryzen 5 5600X, a desktop processor, 1440×900, 4× CPU, `prscope render --html` pages, median of 5 unless noted):
- **2,000-module sample (the cap):** free for input after 1,453 ms; after two exact-output speed-ups (25c0da3) **1,384 ms**. The first plot stop exists at 1,010 ms; selecting a mark paints in 116 ms. At 1×: 290 ms.
- 150-module sample (median of 3): 417 ms. PRScope's own report 3541022 (median of 3): 354 ms.
- The trace's CPU samples for the cap: about 180 ms to read, validate and build the view, about 820 ms to mount the explorer (about 300 ms of it the plot layout, which ADR-0057 runs twice on aggregated reports), about 175 ms of style and layout.

## Options and tradeoffs
- **(a) Keep the target, record the miss, follow up.** Gain: the target keeps meaning what it says. Pay: v0.1.0 ships 0.38 s over on its largest report. Reverse: free.
- **(b) Change the target to the measurement (about 1.5 s).** Rejected: it fits the target to the result.
- **(c) Split the first render now.** A spike (uncommitted) mounted the shell and the List first and drew the plot one frame later: the page was free for input after about 900 ms and the plot after about 1,153 ms (median of 3). The plot is still over 1 s, it appears late with a layout shift, and it changes the first paint and sounding G7 reviewed, inside the release chunk.
- **(d) Measure at 1× and call it met.** Rejected: it drops the 4× condition the target sets.

## Decision
(a): the target stays "usable < 1 s after load at 4× CPU", with "usable" defined as the end of the startup long task; v0.1.0 records the miss (1,384 ms on the 2,000-module cap; the 150-module sample and PRScope's own report meet it), and the fixture is the 2,000-module sample plus the 150-module sample, replacing `hub-900`.

## Because
1. Honest results: the miss is stated with its real figure, in BENCHMARKS, TEST_REPORT and the release notes, not reduced to the 1,010 ms first-stop figure.
2. Robustness: the spike does not meet the target for the plot, so it would trade a known first paint for an unmeasured one late in the release.
3. Simplicity: the follow-up (a split first render, measured against this target) is one piece of work with a clear bar.

## Second opinion
Agree with changes, all adopted: write this ADR rather than only record the miss (TEST_STRATEGY's rule); define "usable" and quote 1,384 ms, not 1,010 ms; state the machine (a desktop processor) and that the laptop case is not verified; replace `hub-900` in all four places; measure the 150-module sample and a self-report at 4× (done, above); time-box a spike of (c) and cite it (done); reject (b) and (d) explicitly.

## Consequences
- TEST_STRATEGY §1, §5 (G7) and §6 and MOTION_PLAN name the 2,000- and 150-module samples instead of `hub-900`.
- Follow-up issue: split the first render so the plot is usable under 1 s at 4× on the cap.
- Not verified: a mid-range laptop (ARCHITECTURE §9's wording); only 4× throttling on a desktop processor was measured.

## Revisit when
The first render is split, the cap or ADR-0057's double layout changes, or a laptop measurement exists.
