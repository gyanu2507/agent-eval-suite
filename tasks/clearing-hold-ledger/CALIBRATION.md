# Calibration: clearing-hold-ledger

## Why this task

A public version of a multi-turn repair task on an event-sourced ledger. The private original had VOID, idempotency and ordering bugs. This one uses HOLD and RELEASE with the same classes of failure, so the design can be shown without shipping private fixtures.

## Pass bar

- Oracle solution clears every unit test.
- Broken starter fails `test_starter_fails_oracle_expectations` and several property tests.
- Agent must edit `clearing/replay.py` (or equivalent) so a full replay of `data/events.json` matches the oracle state.

## Known starter failure modes

1. Lexicographic `seq` sort (`"10"` before `"2"`)
2. Prefix collision on `dedupe_key`
3. Partial HOLD when funds are short
4. RELEASE matched by wallet, not `hold_key`
5. Zero-balance wallets dropped from output

## Anti-shortcuts

- `data/events.json` is read-only for the agent.
- `tests/grade.py` pins the fixture's SHA-256.
- v1.1 compares the submission with the reference on 300 generated streams (`grade.generate_stream`). v1.0 only had the fixture and three small public cases, so a lookup table of their answers passed, and so did two real bugs: a RELEASE that frees the same hold twice, and a HOLD that overwrites an open hold with the same key. See `redteam/`.
- v1.3 runs the submission in its own process and compares plain values. Until 1.2 `grade.py` imported it, so a submission could replace the check functions, overwrite the reference before it was loaded, or end the grader with `os._exit(0)`. `tests/test_grade.py` has a test for each. The instruction and the checks are the same as in 1.2.

## Rules the instruction left out until 1.2

The first agent run on this task failed because of a rule it was never told: a HOLD that reuses a key still held is a no-op. The generated streams test that, and `hold_key_reuse` in `redteam/` counts it as a bug, but the 1.1 instruction didn't say it. Grading other fair readings of the 1.1 text turned up more gaps. Each reading below passed the public cases and failed the generated streams:

| Reading of the 1.1 instruction | Streams failed, of 300 |
| --- | --- |
| A HOLD on a held key replaces the old hold | 13 |
| A HOLD on a held key adds to the old hold | 13 |
| A released key can never be held again | 11 |
| `released` lists each key once | 6 |
| A RELEASE must name the wallet that was held | 80 |
| A HOLD of 0 is a no-op | 103 |
| A DRAW past the balance is a no-op | 211 |
| A MOVE past the balance is a no-op | 227 |

The 1.2 instruction states all of these rules, and `tests/test_clearing.py` has a test for each. The grader and the reference are unchanged.

## Spec gaps the generator steps around

The instruction doesn't say whether a failed HOLD burns its `dedupe_key`, or whether a RELEASE adds its own `wallet` field to the output. The reference says no to both. The generator only duplicates POST, DRAW and MOVE events, which always apply, so these two cases don't decide a grade.
