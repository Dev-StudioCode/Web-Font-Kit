#!/usr/bin/env python3
"""Zero-install convenience runner for Web Font Kit: `python webfontkit.py <cmd>`."""

from pathlib import Path
import sys

_SRC = Path(__file__).resolve().parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from webfontkit.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
