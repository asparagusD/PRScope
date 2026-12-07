# ADR-0066 The actions run their own pinned directory; releases carry a checked wheel for the CLI

Status: accepted · Date: 2026-12-08 · Chunk: C13.6 · Amends ADR-0012 (version source, release artifacts)

## Context
C13.6 asks two things.
- **The version.** It must be set in one place and read everywhere else.
- **The action's install source.** Should the analyze and publish actions keep running PRScope from their own directory at the pinned commit (ADR-0012), or install a release wheel verified by checksum?

Constraints:
- HC2: everything from a pull request is untrusted, and the analyze job runs next to it.
- HC5: least privilege.
- HC6: no index and no server.
- HC8: nothing unverified.
- The dogfood (ADR-0033) and the sandbox pin untagged commits.

Facts:
- **Checked (uv 0.11.7):** uv_build refuses `dynamic = ["version"]` ("missing field `version`"), so the literal lives in pyproject.toml.
- **Checked:** two `uv build` runs gave byte-identical wheel and sdist (zip times 1980-01-01, tar mtimes 0).
- **Checked (docs.github.com, "Immutable releases"):** "Immutable releases are releases where the assets and associated Git tag cannot be changed after publication"; it is a repository setting.
- **Checked ("Security hardening"):** "a tag can be moved or deleted if a bad actor gains access to the repository storing the action".
- **Checked ("Managing custom actions"):** "Move the major version tag (for example, `v1`) to point to the Git ref of the current release".
- **Checked ("GITHUB_TOKEN"):** "events triggered by the `GITHUB_TOKEN` will not create a new workflow run".
- **Not checked verbatim:** that `contents: write` is what creating a release and updating a ref need. The permissions table was beyond what the fetch read. The first tag (C13.7) is the check.

## Options and tradeoffs
- **(A) Own directory at the pinned commit (ADR-0012).** Gain: no network or index in the hostile-data job; works for any pinned SHA; the pin is the whole trust root. Pay: the actions run source files, not the released artifact. Reverse: easy.
- **(B) Release wheel verified by checksum.** Pay:
  - A commit cannot hold the hash of a wheel built from itself, so the pin and the tag would be different commits.
  - It adds a download to the analyze job.
  - It fails for every untagged pin.
  - Without immutable releases, the asset and its sum can be replaced together.
  Reverse: costly once users pin it.
- **(C) A for the actions, plus a release workflow that builds and checks a wheel and sdist for CLI users.** The check proves the wheel holds src/prscope byte for byte. Gain: A's properties, plus downloadable artifacts. Pay: one workflow with `contents: write`.

## Decision
Option C.
- **Version:** the one literal is pyproject.toml's. `prscope.__version__` is read lazily from the code that runs: the pyproject.toml beside `src/` when it names prscope, else the installed metadata only when that distribution owns this `__init__.py`, else `0+unknown`.
- **Release workflow:** release.yml runs verify, builds and checks, then publishes a draft release with SHA256SUMS before making it public, then moves `v0`. Only that last job holds `contents: write`, and it runs no build tool.

## Because
1. **Security:** the hostile-data job stays off the network and any index, and the write job fetches nothing from an index.
2. **Honest results:** the version names the code that runs, and no other install of the name can lend its version.
3. **Determinism:** reproducible builds and an exact `uv_build==0.11.7`.
4. **Simplicity:** the existing install path is unchanged.

## Second opinion
Agree with changes, adopted except where noted.
- **(1) Keep a literal in `__init__.py` with a test.** Rejected: the brief asks for one place, and uv_build forces it into pyproject.toml. Its failure stories are answered instead:
  - the version comes from the code that runs, metadata only when owned;
  - no import-time I/O;
  - no crash for a vendored copy (tests).
- **(2) Checksums mean little without immutable releases.** Adopted: they are called transport checksums, and the release is drafted, filled, then published. Enabling the setting is the owner's step before C13.7.
- **(3) Pin uv_build exactly; keep the write job free of build tools.** Adopted.
- **(4) Compare contents, not names.** Adopted (`tools/wheel_check.py`).
- **(5) Bump to 0.1.1.dev0 after the tag.** Adopted as a C13.7 step.
- **(6) Tell CLI users to run `prscope` or `python -I -m prscope`.** Adopted (README).

## Consequences
- `python tools/dev.py package` builds and checks locally exactly as release.yml does.
- The examples and README pin a release's full SHA with `# v0.1.0`. They explain `@v0` as convenient but weaker.
- A tag's own commit cannot name its SHA, so the pins move in the commit after the tag.
- SECURITY_REVIEW §3's `importlib` grep now also finds `importlib.metadata`, which reads our own distribution only.

## Revisit when
- PRScope is published to PyPI.
- Immutable releases cannot be enabled.
- A user needs the actions to run a released artifact rather than the pinned source.
