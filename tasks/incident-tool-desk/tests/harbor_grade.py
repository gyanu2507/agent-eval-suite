"""Score the audit and resolution an agent left behind, with the task's own verifier.

Harbor runs this in the grading container: harbor_grade.py <app> <log folder>.
The instruction says the audit is what gets replayed, so no submitted code
runs here. The desk, scenario and verifier come from the grading image.
"""

import sys
from pathlib import Path

import grade
import isolate


def main(submitted: Path, out: Path) -> None:
    with isolate.collected(submitted) as app:
        artifacts = app / "artifacts"
        try:
            verifier = grade._load(grade.APP / "verifier.py", "verifier")
            result = verifier.score(grade.SCENARIO, artifacts / "audit.jsonl", artifacts / "resolution.json")
        except Exception as exc:  # a missing or malformed artifact is a fail, not a grader error
            result = {"pass": False, "checks": {"replay": False}, "error": repr(exc)}
        untouched = isolate.unchanged(app, grade.APP, ["data/scenario.json"])
        result["checks"]["fixtures_unchanged"] = untouched
        result["pass"] = result["pass"] and untouched
    isolate.write_reward(out, result)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
