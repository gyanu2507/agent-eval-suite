# Calibration: slot-ring-buffer

## Why this task

A public systems task modeled on FIFO and packet-path tasks, cut down to a dual-consumer ring with a drop-incoming policy. It has no HDL and no private netlist fixtures.

## Pass bar

- Oracle clears all unit tests.
- Starter fails the dual-consumer and drop-policy checks.
- Agent implementation must keep unread packets for the slow consumer and never overwrite them.

## Anti-shortcuts

- Capacity edge cases (N=1, N=2) are covered.
- Occupancy is derived from cursors, not a stale size counter the agent can fake in isolation.
- Tests import the module under test and drive the public API only.
- v1.1 replays 500 random write/read sequences (capacity 1 to 6, seq wrapping at 2**16) and compares every return value and `stats()` with the reference. v1.0 had four scripted scenarios, which missed a ring that counts empty reads and one that rejects a wrapped seq. See `redteam/`.
- v1.2 runs the submission in its own process and compares plain values. Until 1.1 `grade.py` imported it, so a submission could replace the check functions, return objects that claim to equal anything, overwrite the reference before it was loaded, or end the grader with `os._exit(0)`. `tests/test_grade.py` has a test for each. The instruction and the checks are the same as in 1.1.
