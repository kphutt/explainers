#!/usr/bin/env python3
"""How many of the last 20 merged changes touched a page a visitor opens?

    python scripts/page_share.py            # origin/main; run git fetch first
    python scripts/page_share.py --at REV   # as it stood at an older commit

The site is its pages, and work on the checks around them can grow until the pages stand still.
The backlog step runs this before it orders the open work (AGENTS.md, "Backlog"). Under MARK it
exits 1: page work goes first, and a row that only adds a test or a check waits, unless
something broke on the live site.

A merge counts when it changed a file under pages/ that is served, so a README.md or a .txt does
not count. Backlog syncs are left out altogether. The number counts merges, not effort, and it
cannot tell a new explainer from a one-word fix, so it orders the work and never blocks a pull
request.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
LAST = 20
# 40%. Teams that DORA ranked medium said 40% of their time went to new work, and the top two groups
# said 50% (https://dora.dev/capabilities/well-being/). Merges are not hours, so the mark is a guess to tune.
MARK = 8
SYNC = "chore(backlog)"


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, encoding="utf-8", check=True).stdout


def merges(rev: str) -> list[tuple[str, list[str]]]:
    """Each change on main up to rev, newest first: its title line and the files it touched."""
    # Without quotePath=false, git wraps a name with an accent in quotes, so it no longer starts with pages/.
    log = git("-c", "core.quotePath=false", "log", "--first-parent", "--name-only", "--format=%x01%h %s", rev, "--")
    found = []
    for entry in log.split("\x01")[1:]:
        title, *files = entry.splitlines()
        found.append((title, [f for f in files if f]))
    return found


def counted(found: list[tuple[str, list[str]]]) -> list[tuple[str, bool]]:
    """The newest LAST changes that are not backlog syncs, each with whether it touched a page."""
    work = [(title, files) for title, files in found if not title.split(" ")[1].startswith(SYNC)]
    return [(title, any(f.startswith("pages/") and not f.endswith(("README.md", ".txt")) for f in files))
            for title, files in work[:LAST]]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--at", default="origin/main", metavar="REV", help="count back from this commit")
    at = ap.parse_args().at
    if git("rev-parse", "--is-shallow-repository").strip() == "true":
        print("This clone is shallow, and git lists its oldest commit as adding every file. Run: git fetch --unshallow")
        return 1
    rows = counted(merges(at))
    if len(rows) < LAST:
        print(f"Only {len(rows)} changes to count, and the number needs {LAST}.")
        return 1
    for title, page in rows:
        print("page " if page else "     ", title)
    pages = sum(page for _, page in rows)
    said = f"{pages} of the last {LAST} changes touched a page; the mark is {MARK}."
    if pages < MARK:  # one line either way, because the backlog step copies the last one
        print(said, "Put page work first. A row that only adds a test or a check waits, unless something broke live.")
        return 1
    print(said)
    return 0


if __name__ == "__main__":
    sys.exit(main())
