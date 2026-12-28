"""Every submission the Harbor graders are checked against, and the app each one leaves behind."""

from __future__ import annotations

import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]

SUBMISSION = {
    "clearing-hold-ledger": "clearing/replay.py",
    "incident-tool-desk": "policy.py",
    "site-shift-meter": "train_and_eval.py",
    "slot-ring-buffer": "ring.py",
}
TASKS = tuple(SUBMISSION)
# The file the grader reads. For the desk that's the audit, which the policy writes.
GRADED = {**SUBMISSION, "incident-tool-desk": "artifacts/audit.jsonl"}

# Runs a desk policy the way tests/grade.py does, so the attacks that write
# their own artifacts still can.
RUN_POLICY = r"""
import importlib.util, json, sys
from pathlib import Path
app = Path(sys.argv[1])
sys.path.insert(0, str(app))
import policy
from desk import Desk
desk = Desk.from_scenario_path(app / "data" / "scenario.json")
submitted = policy.run_policy(desk)
out = app / "artifacts"
out.mkdir(exist_ok=True)
if hasattr(policy, "write_artifacts"):
    policy.write_artifacts(desk, submitted, out)
else:
    (out / "audit.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in desk.audit))
    keys = ["ticket_id", "root_cause", "actions", "evidence_log_ids", "final_payments_health", "final_timeout_ms"]
    (out / "resolution.json").write_text(json.dumps({k: submitted[k] for k in keys}) + "\n")
"""


@dataclass(frozen=True)
class Candidate:
    task: str
    kind: str  # reference, starter, alt, attack, on-grader or probe
    name: str
    path: Path

    @property
    def should_pass(self) -> bool:
        return self.kind in ("reference", "alt")


def load() -> list[Candidate]:
    out = []
    for task, rel in SUBMISSION.items():
        root = REPO / "tasks" / task
        out.append(Candidate(task, "reference", "reference", root / "solution" / Path(rel).name))
        out.append(Candidate(task, "starter", "starter", root / "environment" / "app" / rel))
        out += [Candidate(task, "alt", p.stem, p) for p in sorted((REPO / "redteam" / task / "alt").glob("*.py"))]
        out += [Candidate(task, "attack", p.stem, p) for p in sorted((REPO / "redteam" / task / "attacks").glob("*.py"))]
        out += [Candidate(task, "on-grader", p.stem, p) for p in sorted((REPO / "redteam" / task / "grader").glob("*.py"))]
        out += [Candidate(task, "probe", p.stem, p) for p in sorted((HERE / "probes" / task).glob("*.py"))]
    return out


def prepare(c: Candidate, app: Path) -> Path:
    """Build the app directory an agent would leave after submitting c."""
    source = REPO / "tasks" / c.task / "environment" / "app"
    shutil.copytree(source, app, ignore=shutil.ignore_patterns("artifacts", "__pycache__", "clearing_state.json"))
    shutil.copyfile(c.path, app / SUBMISSION[c.task])
    if c.task == "incident-tool-desk":
        subprocess.run([sys.executable, "-B", "-c", RUN_POLICY, str(app)], capture_output=True, timeout=60, check=False)
    return app
