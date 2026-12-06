#!/usr/bin/env python3
"""THE WORLD -- Saturday 5 December 2026 (Fleet Proton v2).

One broadsheet page summing up the world's news of Saturday 5 December
2026: 32 dated stories, 13 hero cards, 6 continents + space.

Winner-pattern rebuild of the v1 page: dated navy masthead, "Saturday in
numbers" strip, "The day in UTC" timeline, lead story = Russian strikes
kill 12 in Ukraine, big illustrated heroes.

This program only copies the pre-rendered entry.png that ships in this
repository to the output directory. Python standard library only, no
network at run time, deterministic -- every run writes byte-identical
output (the same file it was given).

Run:  MAKEFUN_OUTPUT_DIR=out python3 main.py
Writes: <output>/entry.png  (1024x1024, <1 MiB)
"""

import os
import shutil
from pathlib import Path

BASE = Path(__file__).resolve().parent


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    src = BASE / "entry.png"
    dst = Path(out_dir) / "entry.png"
    shutil.copyfile(src, dst)
    print(f"wrote {dst} {dst.stat().st_size} bytes")


if __name__ == "__main__":
    main()
