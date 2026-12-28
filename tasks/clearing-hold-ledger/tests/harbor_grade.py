"""Grade the app an agent left behind, with the checks in grade.py.

Harbor runs this in the grading container: harbor_grade.py <app> <log folder>.
The submitted replay runs in its own process, so it can't reach these checks.
The fixture check looks at the agent's copy of data/events.json.
"""

import sys
from pathlib import Path

import grade
import isolate


def main(submitted: Path, out: Path) -> None:
    with isolate.collected(submitted) as app:
        reference = grade.load_replay(grade.REFERENCE)
        grade.EVENTS = app / "data" / "events.json"
        worker = isolate.Worker(app, "clearing.replay", "replay_events")
        try:
            result = grade.check(lambda: worker.call, reference)
        finally:
            worker.close()
    isolate.write_reward(out, result)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
