#!/usr/bin/env python3
"""Copy into each task's tests/ folder what its grading image needs.

Harbor builds the grading image from tests/ alone, so the reference solution,
the untouched app files and the shared helpers have to be in there. Run this
after changing any of them. --check only reports what is out of date.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASKS = HERE.parents[1] / "tasks"

# What each grader reads outside tests/.
PRISTINE = {
    "clearing-hold-ledger": ["solution/replay.py"],
    "incident-tool-desk": [
        "environment/app/desk.py",
        "environment/app/verifier.py",
        "environment/app/data/scenario.json",
    ],
    "site-shift-meter": [
        "environment/app/baseline.py",
        "environment/app/data/train.csv",
        "environment/app/data/eval.csv",
    ],
    "slot-ring-buffer": ["solution/ring.py"],
}
SHARED = ["isolate.py", "test.sh"]


def _pairs() -> list[tuple[Path, Path]]:
    pairs = []
    for task, files in PRISTINE.items():
        tests = TASKS / task / "tests"
        pairs += [(HERE / name, tests / name) for name in SHARED]
        pairs += [(TASKS / task / name, tests / "pristine" / name) for name in files]
    return pairs


def stale() -> list[str]:
    pairs = _pairs()
    wanted = {copy for _, copy in pairs}
    extra = [p for task in PRISTINE for p in (TASKS / task / "tests" / "pristine").rglob("*") if p.is_file()]
    out = [copy for source, copy in pairs if not copy.is_file() or copy.read_bytes() != source.read_bytes()]
    out += [p for p in extra if p not in wanted]
    return sorted(str(p.relative_to(TASKS.parent)) for p in out)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="report stale files and change nothing")
    if parser.parse_args().check:
        out = stale()
        print("\n".join(f"out of date: {name}" for name in out) or "up to date")
        return 1 if out else 0
    for source, copy in _pairs():
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(source, copy)
    left = stale()
    print("\n".join(f"not made by this script, delete it by hand: {name}" for name in left) or "synced")
    return 1 if left else 0


if __name__ == "__main__":
    sys.exit(main())
