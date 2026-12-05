---
title: Quick start
order: 10
summary: Add PRScope to a repository in two files, and what the first pull request shows. No account, no secret, no server.
section: Getting started
---

PRScope is two GitHub Actions workflows. The first reads each pull request and writes a report; the second posts it as one comment and keeps it up to date. Both run on GitHub's own runners with the workflow's own token. There is nothing to sign up for and no secret to add.

> **Note:** PRScope is a pre-release. The actions and their inputs will change before v0.1.0, and the examples below are pinned to a pre-release commit.

## 1. Copy the two workflows

Copy both files into `.github/workflows/` in your repository's default branch. They are the recommended, fork-safe set: [Fork-safe setup](../fork-safe-setup/) explains what each one may do.

[[figure:workflow:examples/fork-safe/prscope-analyze.yml]]

[[figure:workflow:examples/fork-safe/prscope-publish.yml]]

Keep the pins as they are: each action is pinned by its full commit SHA, never by a tag or a branch.

## 2. Open a pull request

The comment appears once both files are on the default branch: GitHub runs a `workflow_run` workflow only from there. Until then, the analysis still runs on every pull request and writes the report to the job summary.

The comment says, for the pull request's head commit:

- which Python files changed;
- which modules import them, directly and through other modules, each with how sure the link is;
- which tests are related, and how;
- a potential change impact from 0 to 100, with every factor that makes it up;
- what the analysis could not see.

The [demo](../../demo/) shows the explorer, one HTML file that draws the same report as a plot. Newer versions of the analyze action upload it with each run and the comment links it; the pre-release the examples are pinned to does not upload it yet.

## 3. If the comment looks wrong

Most surprises come from how imports are resolved. A repository that imports its code from a directory other than `src` or the repository root needs its roots set; [Configuration](../configuration/) has the keys, and the report prints `roots-suspect` when the roots look wrong.

## A simpler set, with less protection

For a repository that never takes pull requests from forks, one workflow can analyse and publish:

[[figure:workflow:examples/simple/prscope.yml]]

It is simpler, but one job then holds the pull request's files and a write token at the same time, and fork pull requests get no comment. Prefer the fork-safe set unless forks cannot run workflows in your repository.
