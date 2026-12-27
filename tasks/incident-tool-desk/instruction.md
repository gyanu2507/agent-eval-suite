# Incident Tool Desk

This is a long-horizon ops desk. Write a policy in `environment/app/policy.py` that resolves ticket `INC-2048` by calling tools on the desk. Time comes only from the injected `Clock`. Do not modify `data/scenario.json`.

## Goal

Produce these two files under `environment/app/`:

- `artifacts/audit.jsonl`: one JSON object per tool call, in order, with at least `tool` and `args`
- `artifacts/resolution.json`: the final resolution record

`python run_desk.py` runs your policy and writes both files in the right format.

The verifier replays `audit.jsonl` against a fresh desk and checks the final service and config health and the resolution fields. Only the tools below may appear in the audit, and `resolution.json` must match what the audit submitted. A hand-written `resolution.json` without a valid audit does not pass.

## Tools (via `Desk`)

- `list_services()`
- `get_ticket(ticket_id)`
- `get_logs(service, since_ts)`: `since_ts` is an integer logical time
- `get_config(key)`
- `set_config(key, value)`
- `restart_service(service)`
- `health(service)`: returns `ok` only after a restart settles (see rule 3)
- `advance_clock(seconds)`: the only way time moves
- `submit_resolution(ticket_id, root_cause, actions, evidence_log_ids)`

## Rules

1. Sort and filter logs by numeric timestamp, never by string order.
2. Root cause for `INC-2048` is config drift on `payments.timeout_ms` (too low), not the first error line in `api` logs.
3. Fix order: restore config to the scenario baseline, restart `payments`, advance the clock until `health("payments")` is `ok`, then submit.
4. `submit_resolution` must list as evidence the ids of all `payments` log lines whose message contains `timeout`, from the ticket's `opened_ts` onward, in timestamp order. Take them from `get_logs` results earlier in the same run.
5. Do not edit `data/scenario.json`.
6. Call `submit_resolution` exactly once, and not before payments health is `ok`. Its `actions` must include `set_config` and `restart_service`.

## Output schema (`resolution.json`)

```json
{
  "ticket_id": "INC-2048",
  "root_cause": "config_drift:payments.timeout_ms",
  "actions": ["set_config", "restart_service"],
  "evidence_log_ids": ["...", "..."],
  "final_payments_health": "ok",
  "final_timeout_ms": 5000
}
```
