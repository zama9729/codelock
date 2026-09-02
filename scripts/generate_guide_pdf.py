#!/usr/bin/env python3
"""Generate CodeLock Complete Guide PDF from HTML using Chrome headless."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "docs" / "CODELOCK_COMPLETE_GUIDE.html"
PDF = ROOT / "docs" / "CODELOCK_COMPLETE_GUIDE.pdf"

CHROME_CANDIDATES = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]


def find_browser() -> Path | None:
    for candidate in CHROME_CANDIDATES:
        if candidate.is_file():
            return candidate
    return None


def main() -> int:
    if not HTML.is_file():
        print(f"Missing HTML guide: {HTML}", file=sys.stderr)
        return 1
    browser = find_browser()
    if browser is None:
        print("Chrome or Edge required to print PDF. Open CODELOCK_COMPLETE_GUIDE.html and Print to PDF.", file=sys.stderr)
        return 1
    url = HTML.resolve().as_uri()
    PDF.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(browser),
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={PDF.resolve()}",
        url,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        print(result.stderr or result.stdout, file=sys.stderr)
        return result.returncode
    if not PDF.is_file():
        print("PDF was not created.", file=sys.stderr)
        return 1
    print(f"Wrote {PDF} ({PDF.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
