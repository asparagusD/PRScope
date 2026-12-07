---
name: A result looks wrong
about: A module, test or score in a PRScope report that you did not expect, or one you expected and did not get.
title: ""
---

<!--
Security problems: do not open an issue. Follow SECURITY.md instead.

Paste only what you are happy to publish: this repository is public. Replace private
paths or names if you need to; say that you did.
-->

## What you expected and what the report says

<!-- For example: "src/app/views.py is listed as affected at 2 hops, but it does not import
anything from src/app/models.py", or "tests/test_billing.py is not listed as related". -->

## `prscope why` or `prscope graph --explain` output

<!--
For a module that is (or is not) listed as affected, run from a clone of the repository,
with the full commit ids from the comment's footer:

    prscope why <file> --base <base commit id> --head <head commit id>

For an import that resolved to the wrong file, or did not resolve:

    prscope graph --at <head commit id> --explain <file>

Both print the chain or the resolution one import per line, with its basis. Paste the whole
output between the fences.
-->

```text

```

## The report

- PRScope version (the comment's footer, or `prscope --version`):
- Python version that ran it:
- Configuration (`[tool.prscope]`), if any:
- Score and level, if the question is about the score (`prscope explain-risk` output helps):

## Anything else

<!-- Repository layout (src/, monorepo with several roots), a link to a public pull request
if there is one. -->
