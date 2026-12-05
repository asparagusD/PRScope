"""Read report.json from another run's artifact, treating it as hostile (T8, ADR-0012).

The analyze run may be a fork's, running the fork's own workflow, so everything about the
artifact is a claim. Only the triggering attempt's artifact counts
(``prscope-report-<run_attempt>``, ADR-0017); more than one match is refused. The zip is
downloaded through the API's 302 to the storage host without the token, capped in bytes
as it arrives. Inside it: at most ``artifact_max_entries`` entries with plain names, one
``report.json``, stored or deflated, not encrypted, read with a cap and never extracted.
Declared sizes are ignored.
"""

from __future__ import annotations

import io
import zipfile
import zlib
from typing import Any
from urllib.parse import quote

from prscope.github.client import Client, GitHubError
from prscope.model.policy import DEFAULT_PUBLISH, DEFAULT_REPORT, PublishPolicy, ReportPolicy

REPORT_NAME = "report.json"
_COMPRESSIONS = frozenset({zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED})
_ENCRYPTED = 0x1


class ArtifactRefused(ValueError):
    """No usable report: the reason is fixed text, never content from the artifact."""


def artifact_name(attempt: int) -> str:
    return f"prscope-report-{attempt}"


def explorer_name(attempt: int) -> str:
    """The analyze action's explorer artifact for one run attempt (ADR-0047)."""
    return f"prscope-explorer-{attempt}"


def _matching(client: Client, repository: str, run_id: int, name: str) -> list[dict[str, Any]]:
    """The run's unexpired artifacts with exactly this name."""
    path = f"/repos/{repository}/actions/runs/{run_id}/artifacts?name={quote(name)}&per_page=100"
    listing = client.request("GET", path).json()
    artifacts = listing.get("artifacts") if isinstance(listing, dict) else None
    if not isinstance(artifacts, list):
        raise ArtifactRefused("the artifact list is not a list")
    return [
        a
        for a in artifacts
        if isinstance(a, dict) and a.get("name") == name and a.get("expired") is False
    ]


def has_explorer(client: Client, repository: str, run_id: int, attempt: int) -> bool:
    """Whether the run attempt uploaded exactly one explorer artifact; only then may the
    comment say an interactive report is attached (ADR-0047). Its content is never read.
    The line is optional, so a failed or odd answer means no line, never a failed comment."""
    try:
        return len(_matching(client, repository, run_id, explorer_name(attempt))) == 1
    except (ArtifactRefused, GitHubError, ValueError):
        return False


def find(client: Client, repository: str, run_id: int, attempt: int) -> int:
    """The id of the triggering attempt's report artifact; exactly one must exist."""
    name = artifact_name(attempt)
    matches = _matching(client, repository, run_id, name)
    if len(matches) != 1 or type(matches[0].get("id")) is not int:
        raise ArtifactRefused(f"{len(matches)} artifacts named {name}")
    return int(matches[0]["id"])


def _plain(name: str) -> bool:
    return (
        0 < len(name) <= 255
        and "/" not in name
        and "\\" not in name
        and "\x00" not in name
        and name not in (".", "..")
    )


def report_from_zip(
    data: bytes,
    policy: PublishPolicy = DEFAULT_PUBLISH,
    report_policy: ReportPolicy = DEFAULT_REPORT,
) -> bytes:
    """report.json's bytes from the zip, within every cap, or ArtifactRefused."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except (zipfile.BadZipFile, ValueError, EOFError) as error:
        raise ArtifactRefused("not a zip archive") from error
    with archive:
        entries = archive.infolist()
        if len(entries) > policy.artifact_max_entries:
            raise ArtifactRefused(f"more than {policy.artifact_max_entries} entries")
        names = [entry.filename for entry in entries]
        if len(set(names)) != len(names) or not all(_plain(n) for n in names):
            raise ArtifactRefused("entry names are repeated or not plain file names")
        found = [entry for entry in entries if entry.filename == REPORT_NAME]
        if len(found) != 1:
            raise ArtifactRefused("no report.json")
        entry = found[0]
        if entry.compress_type not in _COMPRESSIONS or entry.flag_bits & _ENCRYPTED:
            raise ArtifactRefused("report.json is not stored or deflated, or is encrypted")
        cap = report_policy.max_report_read_bytes
        try:
            with archive.open(entry) as stream:
                content = stream.read(cap + 1)  # never trusts the declared size
        except (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, ValueError) as error:
            raise ArtifactRefused("report.json cannot be read") from error
    if len(content) > cap:
        raise ArtifactRefused(f"report.json is over {cap} bytes")
    return content


def download_report(
    client: Client,
    repository: str,
    artifact_id: int,
    policy: PublishPolicy = DEFAULT_PUBLISH,
) -> bytes:
    """Follow the download's 302 without the token, then read report.json from the zip."""
    try:
        target = client.redirect_target(f"/repos/{repository}/actions/artifacts/{artifact_id}/zip")
        data = client.fetch_without_token(target, policy.artifact_max_bytes)
    except GitHubError as error:
        raise ArtifactRefused(f"download failed ({error.status})") from None
    return report_from_zip(data, policy)
