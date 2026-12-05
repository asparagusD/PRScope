---
title: Reading the report
order: 45
summary: What the comment and the explorer show, from the change at the centre to rings of hops, how sure each link is, related tests and findings, and how to read each mark.
section: Understanding a report
---

Every report answers the same three questions, in the comment and in the explorer: what changed, what might be reached through imports, and why each module is listed.

## The change sits at the centre

The changed Python files are the centre of the plot, filled magenta. Magenta marks this pull request and nothing else: a changed file, its label and its counts. Files that are not Python are listed by name; they have no imports to follow.

## Rings are hops

A module that imports a changed file directly is **one hop** away and sits on the first ring. A module that imports one of those is two hops away, and so on. Each ring is labelled with its distance and how many modules sit on it, so an empty ring still says "0". The modules on each ring are grouped by package, and the list view names every one.

Hops are counted through imports only. A test is a square, with its name set slanted and the word "test"; it is related to the change, not counted as reach.

## How sure each link is

Every edge and every listed module carries a basis. A module's basis is the weakest step on its path back to the change: one conditional import on the way makes the whole path conditional.

[[figure:key]]

- **Confirmed** (solid): an import at module level that always runs.
- **Conditional** (dashed): an import that runs only sometimes, such as one inside a function, under `if` or `try`, or under `if TYPE_CHECKING`. The report says which.
- **Heuristic** (dotted): a test related by its file name only, with no import found. A heuristic link is reported, never followed further.
- **Not analysed** (hatched): a file PRScope could not parse or did not read. Nothing is known about what it imports, so it is named in a fixed place on the plot and in the limitations, never left out.

[How imports are resolved](../import-resolution/) says where each basis comes from.

## Why a module is listed

Selecting a module draws its import path back to the change: one leg per import, each with its file and line and its own line style, and a hop badge on each leg. The explorer's inspector writes the same path out as text and, when the path is not confirmed, names the weakest import and why. The command line gives the same answer with `prscope why`.

## Related tests

A test is related when it imports a changed module, or imports a module that depends on one, or, as a heuristic, when its file name matches a changed module and no import was found. Related means connected by imports or naming. It does not mean the test exercises the changed code. The report also lists changed modules that no test imports.

## Findings

Findings flag unusual things about the change itself: an import that no longer resolves because a module was deleted or renamed, a changed `__init__.py` that other modules import, a change to packaging files, a changed file that could not be parsed, or a change to the configuration. Each one names its file and says what was seen. A change with no findings says so.

## The score and the limits

The report ends with the [potential change impact](../impact-score/), every factor that makes it up, and the [limitations](../limitations/) of this analysis.
