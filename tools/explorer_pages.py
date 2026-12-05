"""Explorer pages for the browser check (THREAT_MODEL T12, ADR-0046), written through the
product's own embedder, prscope.reporting.html:

    python tools/explorer_pages.py OUT_DIR

writes OUT_DIR/hostile.html, the hostile-paths sample with one path also holding U+2028 and
U+2029, and OUT_DIR/hostile.expect.json, the strings the page must show as text (U+2028 and
U+2029 in the explorer's visible-escape form, web/src/ui/text.ts). Standard library and
src/ only, so the CI web job runs it without installing anything.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from prscope.reporting import html, validate  # noqa: E402

SAMPLE = ROOT / "web" / "samples" / "hostile-paths.json"
PLAIN = "dir with spaces/my file.py"
SEPARATED = "dir with seps/my file.py"
EXPECT = [
    "a</script>b.py",
    "<!-- PRSCOPE_REPORT -->.py",
    "quotes/\"double\" 'single'.py",
    "dir\\u{2028}with\\u{2029}seps/my file.py",
]


def hostile_report() -> bytes:
    text = SAMPLE.read_text(encoding="utf-8")
    if PLAIN not in text:
        raise SystemExit(f"explorer_pages: {SAMPLE.name} no longer holds {PLAIN!r}")
    payload = text.replace(PLAIN, SEPARATED).encode("utf-8")
    checked = validate.check(payload)
    if not checked.valid:
        raise SystemExit("explorer_pages: the hostile report does not validate")
    return payload


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: python tools/explorer_pages.py OUT_DIR")
        return 2
    out = Path(argv[0])
    out.mkdir(parents=True, exist_ok=True)
    (out / "hostile.html").write_bytes(html.render(hostile_report()))
    (out / "hostile.expect.json").write_text(json.dumps(EXPECT), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
