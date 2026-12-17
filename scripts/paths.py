"""Resolve paths relative to the checkout, including when launched from elsewhere."""
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / os.environ.get("UPWORD_OUTPUT", "output")


def licensed_html(html: str) -> str:
    """Keep the software license with the reader even if its HTML is copied alone."""
    doctype, rest = html.split("\n", 1)
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8").strip()
    note = "Software only. Teaching materials and fonts: https://github.com/tianjon/upword/blob/main/NOTICE.md"
    return f"{doctype}\n<!--\n{note}\n\n{license_text}\n-->\n{rest}"
