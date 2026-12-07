---
title: The impact score
order: 60
summary: How the potential change impact from 0 to 100 is made from six factors, each capped at its own weight, and what the number is not.
section: Understanding a report
---

Every report carries one number from 0 to 100, its potential change impact. It adds six factors, each capped at its own weight, so every point belongs to one named factor and you can recompute the number from the table.

[[figure:statement]]

## The six factors

The weights are the defaults. They sum to 100 and are read from the merge-base, so a pull request cannot change how it is scored. The last column is PRScope's own change 50edf97..3541022, as its report gives it.

[[figure:factors]]

The inputs are counted over source modules only, not tests, and over confirmed and conditional imports. Two kinds of dependent are listed but not counted: modules that reach the change only through a package's `__init__.py` (unless that `__init__.py` changed in a way that runs code: then they count in transitive reach), and modules that import it only under `if TYPE_CHECKING`.

## Levels

[[figure:levels]]

## Floors

Two conditions lift a lower score to 30, the start of Medium:

- an import in the repository no longer resolves because the pull request deleted or renamed a module it names;
- the analysis was cut short by a limit, or the roots look wrong around a changed module. The score is then a lower bound, and the report says so.

Whether a floor raised the score is shown beside the score.

## What moves the score, and what does not

- More modules importing the change, directly or through others, raise it. So does changing a module many others import, changing more modules, or leaving changed modules without a test that imports them.
- Adding a test never raises it: structural flags come from changed source files and packaging files only.
- Line counts carry no points. A large edit to one leaf module scores like a small one.
- An import inside a function or under `try` counts as fully as a top-level one: it is still a place a reviewer may need to look.

## Changing the weights

The weights, the saturation points and the flag points are in `[tool.prscope.risk]` ([Configuration](../configuration/)). The factor list, the level thresholds and the floors are fixed. Every report's factor table shows the weights it used, and the explorer's full score table says when they are not the defaults.

## Explain a score locally

Run the same analysis on your machine to print every factor with its inputs:

```shell
uv run prscope explain-risk --base "$BASE" --head "$HEAD"
```

The command reads git objects only. It does not install, import or run the code it analyses.
