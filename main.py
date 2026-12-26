#!/usr/bin/env python3
"""Offline sandbox entrypoint for predicted-stocks-week-01.

The grading sandbox has no network and no secrets, so this program
does exactly one thing: copy PREDICTED.json from the repository root
into the output directory, byte for byte.  That file holds the signed
bind receipt for the predicted.gg agent behind this entry
(@northstar-quality-momentum-567p), and the house verifier reads it
from the output to find the agent's real window snapshot.  Because
the sandbox may run the program twice and compare outputs, the copy
must be identical every time, which a plain file copy guarantees.

Live trading is a separate concern handled by bot.py on the entrant's
own machine; nothing here places orders or reads credentials.

Paths can be overridden for local testing:
  MAKEFUN_BOT_DIR     directory holding PREDICTED.json (default /bot)
  MAKEFUN_OUTPUT_DIR  directory to write into (default /output)
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path


def copy_bind_receipt(source_dir: Path, output_dir: Path) -> Path:
    """Copy PREDICTED.json unchanged and return the destination path."""
    source = source_dir / "PREDICTED.json"
    destination = output_dir / "PREDICTED.json"
    output_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    return destination


def run() -> int:
    source_dir = Path(os.environ.get("MAKEFUN_BOT_DIR", "/bot"))
    output_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    try:
        destination = copy_bind_receipt(source_dir, output_dir)
    except OSError as error:
        print(f"could not copy PREDICTED.json from {source_dir}: {error}",
              file=sys.stderr)
        return 1
    print(f"copied bind receipt to {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
