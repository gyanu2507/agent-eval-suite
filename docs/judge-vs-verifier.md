# Judge vs verifier: `incident-tool-desk`

`incident-tool-desk` is a long-horizon tool environment. The verifier replays `audit.jsonl` and checks the desk's state. A naive rubric judge that only reads the text of `resolution.json` passes cheats.

Fixtures: `docs/fixtures/incident-tool-desk/`.

## Rubric judge (text only, weak on purpose)

Score +1 for each:

1. `root_cause` equals `config_drift:payments.timeout_ms`
2. `actions` include both `set_config` and `restart_service`
3. `evidence_log_ids` equals `["L-9","L-11"]`
4. `final_payments_health` is `ok`
5. `final_timeout_ms` is `5000`

Pass threshold: score >= 4 / 5.

This judge never replays the audit or the clock.

## Verifier (artifact-backed)

`tests/verifier.py` replays the audit on a fresh desk. It checks the config, payments health after the restart settles, evidence recomputed from the scenario, and the resolution fields.

## Results (checked-in fixtures)

| Trace | Verifier pass | Judge score | Judge pass (>=4) | What happened |
| --- | --- | --- | --- | --- |
| `oracle-pass` | yes | 5/5 | yes | Config restore, payments restart, clock settle, evidenced submit |
| `starter-fail` | no | 0/5 | no | Lexicographic log sort, restarts `api`, wrong cause |
| `premature-submit` | no | 5/5 | yes | Right fields written, but the clock never advanced through the settle window, so payments was still restarting |

## What the table shows

In `premature-submit` the resolution JSON is perfect and the text judge passes it. The verifier fails `payments_ok` and `resolution_health` after replaying the audit. It's the same class of bug as a fake delta, where the report looks finished and the underlying state isn't.

Reproduce:

```bash
python3 - <<'PY'
from pathlib import Path
import json, sys
sys.path[:0] = ['tasks/incident-tool-desk/environment/app', 'tasks/incident-tool-desk/tests']
from verifier import score
root = Path('docs/fixtures/incident-tool-desk')
sc = Path('tasks/incident-tool-desk/environment/app/data/scenario.json')
for name in ['oracle-pass','starter-fail','premature-submit']:
    d = root/name
    print(name, score(sc, d/'audit.jsonl', d/'resolution.json')['pass'])
PY
```
