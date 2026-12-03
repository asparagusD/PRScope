# ADR-0025 Django's `tests.py` is a test file by default

Status: accepted · Date: 2026-12-04 · Chunk: C7.0 · Amends ADR-0008 (Django line)

## Context
ADR-0008 kept Django's `tests.py` out of the default test patterns until it was checked against Django's documentation. Today a Django app's `app/tests.py` is a source module: when `app/models.py` changes, `tests.py` is listed as affected, adding to direct reach, transitive reach and fan-in, and `models.py` counts in the test gap as having no importing test (RISK_MODEL §3). Configuration comes from the merge-base (ADR-0010), so a user must merge a fix before any PR benefits. SPEC §5 F4 lists the default patterns literally.

## Options and tradeoffs
- **(a) Keep the defaults; document how to add `tests.py`.** Gain: no change. Pay: every default Django layout gets inflated reach and a test gap until configured. Reverse: trivial.
- **(b) Add the exact name `tests.py`.** Gain: the default `startapp` layout is classified correctly. Pay: a project that ships a runtime module named `tests.py` loses it from the affected list; its own dependents stay visible, because the traversal goes through test files (it has no role check; a unit test pins this). Reverse: one pattern.
- **(c) Django's full `test*.py`.** Pay: `testing.py` and `test_utils.py` helper libraries become tests, so library code leaves the affected counts.
- **(d) pytest-django's `tests.py` and `*_tests.py`.** Gain: also `views_tests.py`. Pay: `run_tests.py` and similar scripts, which can import application code, become tests. Neither Django nor pytest has `*_tests.py` as a default.

Facts (checked, context7):
- `/django/django` (topics/testing/overview): "The default startapp template creates a `tests.py` file in the new application"; discovery finds "any file named `test*.py`"; `DiscoverRunner(pattern='test*.py')`.
- `/pytest-dev/pytest-django` (FAQ): pytest's defaults are `test_*.py` and `*_test.py`, "not the same as `test*.py`"; it recommends `python_files = tests.py test_*.py *_tests.py`.

Not checked: how often non-Django projects name a runtime module `tests.py`.

## Decision
(b): the default file-name patterns gain the exact name `tests.py`.

## Because
1. Honest results: the commonest Django layout no longer inflates reach or charges a test gap the project does not have.
2. Honest results: a misclassified runtime `tests.py` still lets its dependents be found.
3. Simplicity: one exact name, no new glob semantics; it stays configurable (C7.5).

## Second opinion
The reviewer agreed with changes and named (d) as the strongest alternative. Adopted: a SPEC amendment (A34); classification tests for `app/tests.py`, `mytests.py`, `tests_helpers.py` and `Tests.py`; a test that dependents beyond a `tests.py` stay found (they do, so no diagnostic is needed). Deferred to C7.5: showing the active test patterns in the report's configuration section, and the README lines on adding `*_tests.py` or removing `tests.py`, which need configuration support. The reviewer asked that ADR-0008 itself be edited; instead its status line points here, since an accepted decision is never edited in place.

## Consequences
- `RolePolicy.test_patterns` default gains `tests.py`; SPEC §5 F4 is amended by A34; DATA_MODEL §10 is updated.
- A `tests.py` never gives a name match: it has no `test_` prefix or `_test` suffix (C7.2 pins this).

## Revisit when
Reports show runtime modules named `tests.py` outside Django, or users ask for `*_tests.py` by default.
