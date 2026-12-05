---
title: Limitations
order: 70
summary: What PRScope cannot see. Every report prints these lines, plus one for each problem its own analysis met, in the comment and in the explorer.
section: Understanding a report
---

PRScope reads imports, not behaviour. A module that depends on a changed file is potentially affected; it is not necessarily broken. A module PRScope does not list may still depend on the change in a way imports do not show. The limitations section says where that line falls for each report. It is printed in full in every report, at every width, and never folded away.

## Printed in every report

[[figure:limitations:fixed]]

The pull request is compared with its merge-base, so a report does not see commits that reached the base branch after the pull request branched. When the branch is behind, the line says by how many commits.

## Printed when they happen

These lines are added when the analysis itself meets a problem, each with how many times it happened. The codes are the diagnostic names in `report.json`.

[[figure:limitations:diagnostics]]

## What the score is not

The potential change impact measures reach through imports. It is not the chance that the change contains a defect, not a judgement of code quality, and not advice to merge or not to merge. Its weights are uncalibrated. [The impact score](../impact-score/) shows every factor.
