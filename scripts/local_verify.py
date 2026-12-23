#!/usr/bin/env python3
"""Run the CI gate locally, on the same terms CI runs it.

It adds no checks of its own: it runs the commands of the `ci` job in
.github/workflows/ci.yml, in the same order:

    python3 scripts/build.py
    python3 scripts/check.py public
    python3 scripts/check_workflows.py
    python3 scripts/check_backlog.py explorables EX
    python3 -m unittest discover -s scripts -p "test_*.py"

The pre-push hook (.pre-commit-config.yaml) runs it with --quick, which leaves out the last
one, the unit tests: they take most of a minute, and the ci job runs them on every pull
request. The secret scan runs at the pre-commit stage instead (gitleaks, in the same config). The
container build needs Docker; with --smoke URL it runs `scripts/smoke.py URL --local` and
`scripts/browser_check.py URL` (which needs Chrome), as the ci job does, against a copy
already running there, such as `docker run --rm -p 8080:8080 --read-only explainers` or
static-web-server started on public/ with server/sws.toml.

What it does add is CI's precondition, a clean output directory: CI builds into a fresh
checkout, and scripts/build.py empties public/ first, so a file deleted from pages/ cannot
outlive it here.

    python scripts/local_verify.py
    python scripts/local_verify.py --quick
    python scripts/local_verify.py --smoke http://127.0.0.1:8080
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def run(cmd: list[str], label: str) -> None:
    print(f"\n$ {' '.join(cmd)}", flush=True)
    if subprocess.run(cmd, cwd=REPO).returncode != 0:
        print(f"\nlocal gate FAILED: {label}", file=sys.stderr)
        sys.exit(1)


def main() -> int:
    args = sys.argv[1:]
    smoke = None
    if args[:1] == ["--smoke"] and len(args) == 2:
        smoke = args[1]
    elif args and args != ["--quick"]:
        sys.exit(__doc__)
    py = sys.executable
    run([py, "scripts/build.py"], "build failed")
    run([py, "scripts/check.py", "public"], "build check failed")
    run([py, "scripts/check_workflows.py"], "workflow check failed")
    run([py, "scripts/check_backlog.py", "explorables", "EX"], "backlog check failed")
    if args == ["--quick"]:
        print("\nquick local gate passed -- the CI ci job also runs the unit tests, a smoke test and a browser check")
        return 0
    run([py, "-m", "unittest", "discover", "-s", "scripts", "-p", "test_*.py"], "unit tests failed")
    if smoke:
        run([py, "scripts/smoke.py", smoke, "--local"], "smoke test failed")
        run([py, "scripts/browser_check.py", smoke], "browser check failed")
    print("\nlocal gate passed -- matches the CI ci job" + (", its smoke test and its browser check" if smoke else " (no smoke test or browser check: pass --smoke URL)"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
