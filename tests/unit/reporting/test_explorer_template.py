"""The packaged explorer template (ADR-0013, ADR-0046): its CSP hashes exactly its own inline
script and style, allows nothing else, and holds one empty report data block. This runs on
every leg of the Python matrix, apart from the web job that builds the file."""

from __future__ import annotations

import base64
import hashlib
import re
from pathlib import Path

ASSET = Path(__file__).resolve().parents[3] / "src" / "prscope" / "reporting" / "assets"
INLINE = re.compile(r"<(script|style)\b([^>]*)>(.*?)</\1>", re.IGNORECASE | re.DOTALL)
CSP = re.compile(r'<meta http-equiv="Content-Security-Policy" content="([^"]*)" />')
EMPTY_BLOCK = '<script type="application/json" id="prscope-report"></script>'
FIXED = {
    "default-src 'none'",
    "font-src data:",
    "img-src data:",
    "connect-src 'none'",
    "frame-src 'none'",
    "form-action 'none'",
    "base-uri 'none'",
}


def _template() -> str:
    return (ASSET / "explorer.html").read_bytes().decode("utf-8")


def _sha(text: str) -> str:
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    return f"'sha256-{base64.b64encode(digest).decode('ascii')}'"


def test_the_csp_hashes_exactly_the_inline_script_and_style() -> None:
    html = _template()
    metas = CSP.findall(html)
    assert len(metas) == 1
    directives = metas[0].split("; ")
    scripts, styles = [], []
    for tag, attrs, body in INLINE.findall(html):
        if tag.lower() == "style":
            styles.append(_sha(body))
        elif "application/json" not in attrs:
            scripts.append(_sha(body))
    assert set(directives) == FIXED | {
        "script-src " + " ".join(scripts),
        "style-src " + " ".join(styles),
    }
    assert len(directives) == len(FIXED) + 2
    assert scripts and styles


def test_the_csp_comes_before_any_script_or_style() -> None:
    html = _template()
    meta = html.index('http-equiv="Content-Security-Policy"')
    first = re.search(r"<(script|style)\b", html, re.IGNORECASE)
    assert first is not None and meta < first.start()


def test_one_empty_data_block_and_no_inline_handlers() -> None:
    html = _template()
    assert html.count(EMPTY_BLOCK) == 1
    assert html.count('id="prscope-report"') == 1
    markup = INLINE.sub("", html)
    assert re.search(r"\son[a-z]+\s*=", markup, re.IGNORECASE) is None
    assert re.search(r"<[a-z][^>]*\sstyle\s*=", markup, re.IGNORECASE) is None


def test_git_keeps_the_template_bytes() -> None:
    attributes = (ASSET.parents[3] / ".gitattributes").read_text(encoding="utf-8")
    assert "src/prscope/reporting/assets/explorer.html -text" in attributes
