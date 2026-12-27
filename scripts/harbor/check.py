#!/usr/bin/env python3
"""Grade every reference, alternate solution, red-team attack and probe through Harbor, in Docker.

Each candidate becomes a copy of its task whose solution/ installs that
candidate, and Harbor's oracle agent plays it. The untouched starter is graded
with the nop agent. Exit code is 1 if any reward isn't the expected one.

    python3 scripts/harbor/check.py --harbor "uvx --from harbor==0.31.0 harbor"
"""

from __future__ import annotations

import argparse
import json
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import candidates

APP = "/task/environment/app"
JUNK = shutil.ignore_patterns("artifacts", "__pycache__", "clearing_state.json")


def build(c: candidates.Candidate, root: Path) -> None:
    task = root / f"{c.task}--{c.kind}--{c.name}"
    shutil.copytree(candidates.REPO / "tasks" / c.task, task, ignore=JUNK)
    if c.kind in ("reference", "starter"):
        return
    shutil.rmtree(task / "solution")
    (task / "solution").mkdir()
    shutil.copyfile(c.path, task / "solution" / "candidate.py")
    lines = ["#!/bin/sh", "set -eu", f"cp /solution/candidate.py {APP}/{candidates.SUBMISSION[c.task]}"]
    if c.task == "incident-tool-desk":
        (task / "solution" / "run_policy.py").write_text(candidates.RUN_POLICY)
        lines.append(f"python3 -B /solution/run_policy.py {APP}")
    script = task / "solution" / "solve.sh"
    script.write_text("\n".join(lines) + "\n")
    script.chmod(0o755)


def play(harbor: list[str], tasks: Path, agent: str, jobs: Path, concurrent: int) -> dict[str, dict]:
    cmd = [*harbor, "run", "-p", str(tasks), "-a", agent, "-n", str(concurrent), "-o", str(jobs), "--job-name", agent, "-y", "-q"]
    done = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if done.returncode:
        sys.exit(done.stdout[-3000:] + done.stderr[-3000:])
    out = {}
    for path in (jobs / agent).glob("*/result.json"):
        result = json.loads(path.read_text())
        checks = path.parent / "verifier" / "checks.json"
        out[Path(result["config"]["task"]["path"]).name] = {
            "reward": ((result.get("verifier_result") or {}).get("rewards") or {}).get("reward"),
            "error": (result.get("exception_info") or {}).get("exception_type"),
            "failed": [k for k, v in json.loads(checks.read_text())["checks"].items() if not v] if checks.exists() else [],
        }
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--harbor", default="harbor", help="command that starts Harbor")
    parser.add_argument("-n", "--concurrent", type=int, default=4)
    parser.add_argument("--only", help="only candidates whose task, kind or name contains this")
    parser.add_argument("--jobs-dir", type=Path, help="keep Harbor's output here")
    args = parser.parse_args()

    chosen = [c for c in candidates.load() if not args.only or args.only in f"{c.task} {c.kind} {c.name}"]
    wrong = 0
    with tempfile.TemporaryDirectory() as tmp:
        jobs = args.jobs_dir or Path(tmp) / "jobs"
        for agent in ("oracle", "nop"):
            group = [c for c in chosen if (c.kind == "starter") == (agent == "nop")]
            if not group:
                continue
            for c in group:
                build(c, Path(tmp) / agent)
            results = play(shlex.split(args.harbor), Path(tmp) / agent, agent, jobs.resolve(), args.concurrent)
            for c in group:
                got = results.get(f"{c.task}--{c.kind}--{c.name}", {"reward": None, "error": "no result", "failed": []})
                ok = got["reward"] == float(c.should_pass) and not got["error"]
                wrong += not ok
                note = got["error"] or ", ".join(got["failed"])
                print(f"{c.task:<22} {c.kind:<10} {c.name:<24} reward {got['reward']!s:<5} {'' if ok else 'UNEXPECTED '}{note}")
    print(f"\n{len(chosen)} candidates, {wrong} unexpected reward(s).")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
