#!/usr/bin/env python3
"""Run pre-publish smoke tests. Test password: CodeLock-Test-2026!"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    print("CodeLock pre-publish smoke test")
    print("Test password: CodeLock-Test-2026!\n")
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/smoke/test_pre_publish.py", "-v"],
        cwd=ROOT,
    )
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
