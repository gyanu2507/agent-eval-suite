"""Grade the app an agent left behind, with the checks in grade.py.

Harbor runs this in the grading container: harbor_grade.py <app> <log folder>.
train_and_eval.py runs as `nobody` on a copy of the agent's app whose data/ and
baseline.py come from the grading image. It can't read the hidden labels.
"""

import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import grade
import isolate

FIXTURES = ["baseline.py", "data/train.csv", "data/eval.csv"]


def main(submitted: Path, out: Path) -> None:
    pristine, baseline = grade.APP, grade._baseline()
    with isolate.collected(submitted) as app:
        untouched = isolate.unchanged(app, pristine, FIXTURES)
        grade.APP = app
        grade._baseline = lambda: baseline
        grade.subprocess = SimpleNamespace(run=isolate.run)
        try:
            (app / "data").mkdir(exist_ok=True)
            for name in FIXTURES:
                shutil.copyfile(pristine / name, app / name)
            result = grade.grade(app / "train_and_eval.py")
        except Exception as exc:  # a missing script or a hang is a fail, not a grader error
            result = {"pass": False, "checks": {"script_ran": False}, "error": repr(exc)}
        result["checks"]["submitted_fixtures_unchanged"] = untouched
        result["pass"] = result["pass"] and untouched
    isolate.write_reward(out, result)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
