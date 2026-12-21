#!/usr/bin/env python3
"""Backwards-compatible standalone CLI entrypoint for Chinese & Cantonese locale auditing.

Invokes the modular `zh_audit` package under `src/zh_audit/` without requiring installation.
"""

from __future__ import annotations

from pathlib import Path
import sys

_REPO_ROOT = Path(__file__).resolve().parent.parent
_SRC_DIR = _REPO_ROOT / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from zh_audit.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
