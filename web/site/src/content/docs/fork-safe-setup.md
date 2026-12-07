---
title: Fork-safe setup
order: 20
summary: The two workflows, what each one may do and why, how the publishing half decides which pull request a report belongs to, and what not to change.
section: Getting started
---

The fork-safe set splits PRScope by privilege. The workflow that reads the pull request can write nothing; the workflow that can write never reads the pull request's files. A pull request from a fork gets a comment without either workflow ever holding a secret.

## PRScope analyze: reads, cannot write

[[figure:workflow:examples/fork-safe/prscope-analyze.yml]]

- **Trigger.** `pull_request`. For a pull request from a fork, GitHub gives this run a read-only token and no secrets.
- **Permissions.** `contents: read` and nothing else. The file sets `permissions: {}` at the top, so a job added later starts with nothing.
- **What it does.** The analyze action checks the pull request out as data only, with full history and without keeping the token in `.git`. It reads Python files from git objects and parses them as text. It never installs, imports or runs anything from the pull request, and PRScope itself runs in Python's isolated mode from outside the checkout.
- **What it leaves.** The report in the job summary, `report.json` uploaded as an artifact for the second workflow, and the one-file explorer as a second artifact.

## PRScope publish: writes, never reads the pull request

[[figure:workflow:examples/fork-safe/prscope-publish.yml]]

- **Trigger.** `workflow_run`, when _PRScope analyze_ completes. GitHub runs this kind of workflow only from the default branch, so a pull request cannot change what it does, only what it is fed.
- **Permissions.** `actions: read`, to list and download the analyze run's artifact, and `pull-requests: write`, to create or edit the one comment.
- **What it does.** It checks nothing out. It downloads the analyze run's `report.json` through the API, checks its size and validates it strictly against the report schema, then renders the comment itself from the validated data. It never posts text taken from the artifact.

## Which pull request a report belongs to

The artifact says which pull request it is for, but an artifact from a fork is untrusted. Before it posts anything, the publish job confirms through the API that:

1. the run is the configured analyze workflow, for a pull request whose base branch is one it publishes for;
2. the run was for a pull request event and succeeded, or failed with an incomplete report;
3. the pull request is open and its head commit is the commit the run analysed;
4. the pull request's head repository and branch are the run's;
5. the report's own head commit is that commit too;
6. right before writing, the pull request is read again: if its head moved, or it changed since its files were checked and they now include a protected path, nothing is written.

With no usable report (none uploaded, invalid, or from a run that was cancelled or failed after its upload), the pull request gets a short "no analysis is available" notice. If any other check fails, nothing is posted. A pull request that changes the files PRScope runs with (always anything under `.github/`, plus any folder you add) gets only a short notice that the run cannot be vouched for.

## Inputs you may set

The publish action takes these inputs:

- `analyze-workflow-path`: the analyze workflow's file path. Keep it equal to where you put that file.
- `base-branches`: the base branches to publish for, separated by spaces. By default, the default branch only.
- `protected-paths`: more path prefixes that make a pull request get only a notice. `.github/` is always one of them; add the folder of any local action or script your analyze workflow runs.
- `comment-author`: the login that owns the comment. By default `github-actions[bot]`.
- `python-version`: the Python that runs PRScope.

The analyze action takes `python-version` too. That version's grammar decides what parses: a file using newer syntax is listed as not analysed.

## What not to change

- Do not switch either trigger to `pull_request_target`, and do not add a checkout of the pull request to the publish workflow. Either would put a write token next to code from the pull request.
- Do not widen the permissions, and keep `permissions: {}` at the top of both files.
- Do not replace the commit pins with tags or branches.
- Do not add steps that install or run your project (tests, linters, `pip install .`) to the analyze job. They belong in a workflow of their own.
- Do not put `${{ }}` expressions from the event into a `run:` script.
- If you rename _PRScope analyze_, change `workflows:` in the publish file to match. Otherwise the publish workflow stops running, without an error.

The [security model](../security/) covers what this design protects against, and what it does not.
