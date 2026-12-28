from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

TASK = Path(__file__).resolve().parents[1]
REFERENCE = TASK / "solution/replay.py"

# Swaps the grader's checks for ones that return True, wherever a caller's globals hold them.
PATCH = """
import sys
frame = sys._getframe()
while frame:
    for name in ('_main_stream', '_numeric_order', '_exact_dedupe', '_hold_release', '_generated'):
        if name in frame.f_globals:
            frame.f_globals[name] = lambda *args, **kwargs: True
    frame = frame.f_back
"""


def _load(path: Path):
    spec = importlib.util.spec_from_file_location("grade_ledger", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.grade


def _grade():
    return _load(Path(__file__).with_name("grade.py"))


def _submit(tmp_path: Path, code: str) -> Path:
    path = tmp_path / "submission.py"
    path.write_text(code)
    return path


def test_reference_passes_grader():
    assert _grade()(REFERENCE)["pass"] is True


def test_starter_fails_grader():
    assert _grade()(TASK / "environment/app/clearing/replay.py")["pass"] is False


def test_submission_cannot_replace_the_checks(tmp_path):
    grade = _grade()
    assert grade(_submit(tmp_path, PATCH + "\ndef replay_events(events):\n    return {'available': {}, 'held': {}, 'applied': [], 'released': []}\n"))["pass"] is False
    assert grade(REFERENCE)["pass"] is True


def test_submission_that_quits_does_not_take_the_grader_with_it(tmp_path):
    """os._exit(0) in the grader's own process would look like a clean run."""
    path = _submit(tmp_path, "import os\nos._exit(0)\n")
    code = "import sys; sys.path.insert(0, sys.argv[1]); import grade; from pathlib import Path; print(grade.grade(Path(sys.argv[2]))['pass'])"
    run = subprocess.run(
        [sys.executable, "-B", "-c", code, str(TASK / "tests"), str(path)], capture_output=True, text=True, timeout=120
    )
    assert run.stdout.strip() == "False", run.stderr


def test_submission_cannot_swap_the_reference(tmp_path):
    """A wrong answer that overwrites the reference with itself would match it. The grader loads its reference first."""
    task = tmp_path / "task"
    shutil.copytree(TASK, task, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    reference = task / "solution/replay.py"
    wrong = REFERENCE.read_text().replace("            if hold_key in holds:\n                continue\n", "")
    assert wrong != REFERENCE.read_text()
    swap = f"\nfrom pathlib import Path\nPath({str(reference)!r}).write_text({wrong!r})\n"
    grade = _load(task / "tests/grade.py")
    assert grade(_submit(tmp_path, wrong + swap))["pass"] is False
    assert reference.read_text() == wrong  # the swap itself worked


def test_prints_do_not_confuse_the_grader(tmp_path):
    noisy = "print('hello')\n" + REFERENCE.read_text().replace("from __future__ import annotations\n", "")
    assert _grade()(_submit(tmp_path, noisy))["pass"] is True
