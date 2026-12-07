---
title: Security model
order: 90
summary: PRScope treats everything in a pull request as hostile. What it never does, how its two workflows are split, and what it does not protect against.
section: Reference
---

PRScope runs on other people's pull requests, so it treats everything in one as hostile: file contents, file names, branch names, titles and the artifacts its own analysis uploads.

## It never runs your code

Python files are read from git objects and parsed with Python's `ast` module, as text. Nothing from the pull request is imported, installed or executed. PRScope itself runs in Python's isolated mode, from outside the checkout, so a file in the pull request cannot change how it starts.

## Two workflows, split by privilege

- **PRScope analyze** runs on `pull_request` with `contents: read` only. It writes the report to the job summary and uploads `report.json`.
- **PRScope publish** runs on `workflow_run` from your default branch, with `pull-requests: write` and `actions: read`. It never checks out the pull request. It validates the artifact strictly, renders the comment itself, and posts only after confirming through the API that the report belongs to that pull request's current head commit, repository and branch.

[Fork-safe setup](../fork-safe-setup/) lists each check and what not to change.

## No pull_request_target, no secrets, no server

PRScope never uses `pull_request_target`, which runs with a write token next to the pull request's code. A pull request from a fork gets a comment without it, and without any secret. The only network calls go to your repository's GitHub API, with the workflow's own token, sent only in an `Authorization` header and never logged.

## Pinned

Use PRScope's actions by full commit SHA, never by a tag or a branch. Every third-party action PRScope uses is pinned the same way.

## Hostile names are escaped

Paths are read NUL-separated, symbolic links and submodules are skipped, and every string from a pull request is escaped for where it goes: Markdown, HTML, JSON inside HTML, and logs. A file name cannot inject markup, mention anyone or forge PRScope's comment marker. Sizes and depths are capped before anything is parsed.

## Configuration from the base

Settings come from the merge-base, so a pull request cannot lower its own score. When a pull request changes them, the report says so.

## The explorer and this site

The explorer is one HTML file with a content security policy that allows only its own inline script and style: it makes no network request. This site is static files with no analytics, no account and no request to any other server.

## What it does not protect against

- someone with write access to your repository, who can change the workflows and the configuration;
- a compromised GitHub, or a compromised action at a pinned commit;
- flaws in Python's parser or in git;
- self-hosted runners, which PRScope does not document.

A pull request that changes the files PRScope runs with (always anything under `.github/`, plus any folder you add) gets only a notice, because the publish job checks the workflow path and the protected paths before it renders anything.

## Reporting a vulnerability

Report it privately through the repository's Security tab (GitHub's private vulnerability reporting is on), not in a public issue.
