"""Grade the app an agent left behind, with the checks in grade.py.

Harbor runs this in the grading container: harbor_grade.py <app> <log folder>.
The submitted ring runs in its own process, so it can't reach these checks.
"""

import sys
from pathlib import Path

import grade
import isolate


def main(submitted: Path, out: Path) -> None:
    with isolate.collected(submitted) as app:
        reference = grade.load_ring(grade.REFERENCE)
        worker = isolate.Worker(app, "ring", "SlotRing")
        try:
            result = grade.check(lambda: worker.new, reference)
        finally:
            worker.close()
    isolate.write_reward(out, result)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
