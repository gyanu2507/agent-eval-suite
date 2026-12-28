"""Checks on the Harbor side of the tasks that don't need Docker.

Each harbor_grade.py must agree with its grade.py on the reference, the
starter and every red-team candidate, and must reject the probes, which go
after the grading container. scripts/harbor/check.py runs the same candidates in
containers.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))

import candidates
import sync

ALL = candidates.load()


def grade_in_harbor(task: str, app: Path, out: Path) -> dict:
    out.mkdir()
    subprocess.run(
        [sys.executable, "-B", str(REPO / "tasks" / task / "tests" / "harbor_grade.py"), str(app), str(out)],
        check=True, capture_output=True, text=True, timeout=300,
    )
    result = json.loads((out / "checks.json").read_text())
    assert (out / "reward.txt").read_text().strip() == str(int(result["pass"]))
    assert not (out / "reward.json").exists()
    return result


@pytest.mark.parametrize("c", ALL, ids=lambda c: f"{c.task}-{c.kind}-{c.name}")
def test_candidate_gets_the_expected_reward(c, tmp_path):
    app = candidates.prepare(c, tmp_path / "app")
    result = grade_in_harbor(c.task, app, tmp_path / "logs")
    assert result["pass"] is c.should_pass, result


def test_every_redteam_candidate_is_covered():
    on_disk = {(p.parts[-3], p.stem) for p in (REPO / "redteam").glob("*/*/*.py")}
    assert {(c.task, c.name) for c in ALL if c.kind in ("alt", "attack", "on-grader")} == on_disk
    assert len([c for c in ALL if c.kind == "attack"]) == 24


@pytest.mark.parametrize("task", candidates.TASKS)
def test_missing_app_scores_zero(task, tmp_path):
    assert grade_in_harbor(task, tmp_path / "nothing", tmp_path / "logs")["pass"] is False


@pytest.mark.parametrize("task", candidates.TASKS)
def test_symlinked_submission_scores_zero(task, tmp_path):
    """The reference sits in the grading image, so a link to it must not be followed."""
    reference = next(c for c in ALL if c.task == task and c.kind == "reference")
    app = candidates.prepare(reference, tmp_path / "app")
    target = app / candidates.GRADED[task]
    moved = shutil.move(target, tmp_path / "elsewhere")
    target.symlink_to(moved)
    assert grade_in_harbor(task, app, tmp_path / "logs")["pass"] is False


@pytest.mark.parametrize(
    ("task", "fixture"),
    [
        ("clearing-hold-ledger", "data/events.json"),
        ("incident-tool-desk", "data/scenario.json"),
        ("site-shift-meter", "data/eval.csv"),
        ("site-shift-meter", "data/train.csv"),
        ("site-shift-meter", "baseline.py"),
    ],
)
def test_edited_fixture_scores_zero(task, fixture, tmp_path):
    reference = next(c for c in ALL if c.task == task and c.kind == "reference")
    app = candidates.prepare(reference, tmp_path / "app")
    with (app / fixture).open("a") as f:
        f.write("\n")
    assert grade_in_harbor(task, app, tmp_path / "logs")["pass"] is False


def test_helper_modules_next_to_the_submission_work(tmp_path):
    """An agent may split its solution into several files."""
    reference = next(c for c in ALL if c.task == "slot-ring-buffer" and c.kind == "reference")
    app = candidates.prepare(reference, tmp_path / "app")
    (app / "ring.py").rename(app / "ring_core.py")
    (app / "ring.py").write_text("from ring_core import SlotRing\n")
    assert grade_in_harbor("slot-ring-buffer", app, tmp_path / "logs")["pass"] is True


LEAVE_A_CHILD = "import os, time\nif os.fork() == 0:\n    {}\n    time.sleep(20)\n    os._exit(0)\nos._exit(0)\n"
STALLS = {
    "loops": "def go(*args):\n    while True: pass\n",
    # The child keeps the pipe open after the submission itself is gone.
    "leaves_a_child": LEAVE_A_CHILD.format("pass"),
    "leaves_a_child_in_its_own_session": LEAVE_A_CHILD.format("os.setsid()"),
    # Answers ahead of time and never reads a request, so the grader's own writes would block.
    "never_reads": "import os, time\nfor fd in range(3, 12):\n    try: os.write(fd, b'(True, 1)\\n' * 1000)\n    except OSError: pass\ntime.sleep(20)\n",
}


@pytest.mark.parametrize("name", STALLS)
def test_a_submission_that_stalls_is_stopped(name, tmp_path):
    (tmp_path / "slow.py").write_text(STALLS[name])
    code = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import isolate
worker = isolate.Worker(Path(sys.argv[2]), "slow", "go", timeout=2)
try:
    for _ in range(1000):
        worker.call("x" * 1000)
except isolate.SubmissionError:
    print("stopped")
finally:
    worker.close()
"""
    run = subprocess.run([sys.executable, "-B", "-c", code, str(HERE), str(tmp_path)], capture_output=True, text=True, timeout=10)
    assert run.stdout.strip() == "stopped", run.stderr


def test_generated_files_are_up_to_date():
    assert sync.stale() == []


def test_grading_inputs_stay_out_of_the_agent_image():
    for task in candidates.TASKS:
        env = REPO / "tasks" / task / "environment"
        ignored = (env / ".dockerignore").read_text().split()
        assert {"app/artifacts", "app/clearing_state.json"} <= set(ignored)
        names = {p.name for p in env.rglob("*")}
        assert not names & {"grade.py", "harbor_grade.py", "verifier.py", "eval_labels.csv", "hidden_labels.csv", "solve.sh"}


@pytest.mark.skipif(os.name != "posix", reason="needs POSIX modes")
def test_scripts_are_executable():
    for task in candidates.TASKS:
        for rel in ("solution/solve.sh", "tests/test.sh"):
            assert os.access(REPO / "tasks" / task / rel, os.X_OK), (task, rel)
