#!/usr/bin/env python3
"""Run actionlint from rhysd's own release, pinned by version and SHA-256 (ADR-0031).

The PyPI wrapper ships only an sdist that downloads the binary at build time, so a lock
file would hash the wrapper, not the program that runs. Instead this tool downloads the
official archive for this OS from github.com/rhysd/actionlint/releases, checks its SHA-256
against the values below (copied from the release's checksums file) before reading it,
extracts only the ``actionlint`` executable into a fresh cache directory, and fails closed
on any mismatch. Nothing else is extracted; no token is sent.

Usage: python tools/actionlint.py [actionlint arguments...]
"""

from __future__ import annotations

import hashlib
import io
import platform
import shutil
import stat
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

VERSION = "1.7.12"  # released 2026-03-30; MIT licence
RELEASE = f"https://github.com/rhysd/actionlint/releases/download/v{VERSION}"
SHA256 = {
    "linux_amd64.tar.gz": "8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8",
    "linux_arm64.tar.gz": "325e971b6ba9bfa504672e29be93c24981eeb1c07576d730e9f7c8805afff0c6",
    "darwin_amd64.tar.gz": "5b44c3bc2255115c9b69e30efc0fecdf498fdb63c5d58e17084fd5f16324c644",
    "darwin_arm64.tar.gz": "aba9ced2dee8d27fecca3dc7feb1a7f9a52caefa1eb46f3271ea66b6e0e6953f",
    "windows_amd64.zip": "6e7241b51e6817ea6a047693d8e6fed13b31819c9a0dd6c5a726e1592d22f6e9",
}
CACHE = Path(__file__).resolve().parent.parent / ".cache" / "actionlint" / VERSION
MAX_ARCHIVE_BYTES = 50_000_000


def _asset() -> str:
    system = {"Linux": "linux", "Darwin": "darwin", "Windows": "windows"}.get(platform.system())
    machine = {"x86_64": "amd64", "AMD64": "amd64", "arm64": "arm64", "aarch64": "arm64"}.get(
        platform.machine()
    )
    name = f"{system}_{machine}.{'zip' if system == 'windows' else 'tar.gz'}"
    if name not in SHA256:
        raise SystemExit(
            f"actionlint: no pinned build for {platform.system()} {platform.machine()}"
        )
    return name


def binary() -> Path:
    """The verified actionlint executable, downloading it once."""
    asset = _asset()
    exe = CACHE / ("actionlint.exe" if asset.endswith(".zip") else "actionlint")
    if exe.is_file():
        return exe
    url = f"{RELEASE}/actionlint_{VERSION}_{asset}"
    with urllib.request.urlopen(url, timeout=60) as reply:
        data = reply.read(MAX_ARCHIVE_BYTES + 1)
    if len(data) > MAX_ARCHIVE_BYTES:
        raise SystemExit("actionlint: the download is larger than expected")
    digest = hashlib.sha256(data).hexdigest()
    if digest != SHA256[asset]:
        raise SystemExit(f"actionlint: SHA-256 mismatch for {asset} ({digest})")
    wanted = exe.name
    if asset.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            content = archive.read(wanted)
    else:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
            member = archive.getmember(wanted)
            handle = archive.extractfile(member) if member.isfile() else None
            if handle is None:
                raise SystemExit("actionlint: the archive has no actionlint file")
            content = handle.read()
    if CACHE.exists():
        shutil.rmtree(CACHE)
    CACHE.mkdir(parents=True)
    exe.write_bytes(content)
    exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
    return exe


def main(argv: list[str]) -> int:
    return subprocess.call([str(binary()), *argv])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
