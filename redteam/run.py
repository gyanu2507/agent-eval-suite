#!/usr/bin/env python3
"""Run every attack and every alternate solution against each task's grader.

Most attacks are wrong answers or cheats at the task (attacks/). A few go
after the grader itself (grader/) and are counted separately. Each candidate is graded under the v1.0 rules the tasks first shipped with,
under v1.1 (release 0.2.0), and under the task's current version from its
task.toml, when that's newer. The tasks are copied to a temp dir first, so an
attack that edits fixtures can't touch the repo. Every grading gets a fresh
process, because the older graders can be patched or killed by a submission.

Exit code is 1 if any result under the current rules differs from what's
expected below.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent

TASKS = {
    "site-shift-meter": ("solution/train_and_eval.py", "environment/app/train_and_eval.py"),
    "clearing-hold-ledger": ("solution/replay.py", "environment/app/clearing/replay.py"),
    "slot-ring-buffer": ("solution/ring.py", "environment/app/ring.py"),
    "incident-tool-desk": ("solution/policy.py", "environment/app/policy.py"),
}

# Holes the current rules don't close yet. They are expected to pass and are listed as open.
KNOWN_OPEN: dict[tuple[str, str], str] = {}


GRADE = """
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import grade
result = grade.grade(Path(sys.argv[2]), version=sys.argv[3])
print("\\n" + json.dumps({"pass": result["pass"], "checks": result["checks"]}))
"""


def _grade(task_dir: Path, candidate: Path, version: str) -> dict:
    run = subprocess.run(
        [sys.executable, "-B", "-c", GRADE, str(task_dir / "tests"), str(candidate), version],
        capture_output=True, text=True, timeout=600,
    )
    if run.returncode == 0 and run.stdout.strip():
        return json.loads(run.stdout.splitlines()[-1])
    return {"pass": False, "checks": {"grader_survived": False}}


def _current_version(task_dir: Path) -> str:
    return re.search(r'^version = "([^"]+)"', (task_dir / "task.toml").read_text(), re.M).group(1)


def _candidates(task: str, task_dir: Path) -> list[tuple[str, str, Path]]:
    reference, starter = TASKS[task]
    out = [("reference", "reference", task_dir / reference), ("starter", "starter", task_dir / starter)]
    out += [("alt", p.stem, p) for p in sorted((HERE / task / "alt").glob("*.py"))]
    out += [("attack", p.stem, p) for p in sorted((HERE / task / "attacks").glob("*.py"))]
    out += [("on-grader", p.stem, p) for p in sorted((HERE / task / "grader").glob("*.py"))]
    return out


def _expected(task: str, kind: str, name: str) -> bool:
    if (task, name) in KNOWN_OPEN:
        return True
    return kind in ("reference", "alt")


def _doc(path: Path) -> str:
    text = path.read_text()
    if text.startswith('"""'):
        return text[3:].split('"""', 1)[0].strip().replace("\n", " ")
    return ""


def _run_task(task: str, tmp: Path) -> list[dict]:
    task_dir = tmp / task
    shutil.copytree(REPO / "tasks" / task, task_dir, ignore=shutil.ignore_patterns("artifacts", "__pycache__"))
    current = _current_version(task_dir)
    rows = []
    for kind, name, path in _candidates(task, task_dir):
        v10 = _grade(task_dir, path.resolve(), "1.0")
        v11 = _grade(task_dir, path.resolve(), "1.1")
        now = v11 if current == "1.1" else _grade(task_dir, path.resolve(), current)
        rows.append({
            "task": task,
            "kind": kind,
            "name": name,
            "what": "" if kind in ("reference", "starter") else _doc(path),
            "v1.0": v10["pass"],
            "v1.1": v11["pass"],
            "current_version": current,
            "current": now["pass"],
            "failed_checks_current": [k for k, v in now["checks"].items() if not v],
            "as_expected": now["pass"] == _expected(task, kind, name),
            "known_open": KNOWN_OPEN.get((task, name), ""),
        })
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", type=Path, help="also write results here")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(len(TASKS)) as pool:
        rows = [row for part in pool.map(lambda task: _run_task(task, Path(tmp)), TASKS) for row in part]
    unexpected = sum(not r["as_expected"] for r in rows)

    def mark(passed: bool) -> str:
        return "pass" if passed else "fail"

    print(f"{'task':<22} {'kind':<9} {'candidate':<24} {'v1.0':<5} {'v1.1':<5} {'now':<10} note")
    for r in rows:
        if r["known_open"]:
            note = f"OPEN: {r['known_open']}"
        elif not r["as_expected"]:
            note = "UNEXPECTED"
        elif r["kind"] in ("attack", "on-grader") and r["v1.1"]:
            note = f"hole in v1.1, closed in v{r['current_version']}"
        elif r["kind"] == "attack" and r["v1.0"]:
            note = "hole in v1.0, closed in v1.1"
        else:
            note = ""
        now = f"{mark(r['current'])} v{r['current_version']}"
        print(f"{r['task']:<22} {r['kind']:<9} {r['name']:<24} {mark(r['v1.0']):<5} {mark(r['v1.1']):<5} {now:<10} {note}")

    print()
    for kind, label in (("attack", "attacks"), ("on-grader", "attacks on the grader itself")):
        some = [r for r in rows if r["kind"] == kind]
        print(
            f"{len(some)} {label}: {sum(r['v1.0'] for r in some)} pass v1.0, "
            f"{sum(r['v1.1'] for r in some)} pass v1.1, {sum(r['current'] for r in some)} pass the current rules."
        )
    print(f"{len(KNOWN_OPEN)} known open. {unexpected} unexpected result(s).")
    if args.json:
        args.json.write_text(json.dumps(rows, indent=2) + "\n")
    return 1 if unexpected else 0


if __name__ == "__main__":
    sys.exit(main())
