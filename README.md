# agent-eval-suite

Reference tasks and a technical report on catching no-op "wins" in agent evaluation.

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.23829461.svg)](https://doi.org/10.5281/zenodo.23829461)
[![reproduce](https://github.com/gyanu2507/agent-eval-suite/actions/workflows/reproduce.yml/badge.svg)](https://github.com/gyanu2507/agent-eval-suite/actions/workflows/reproduce.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Outcome tests can certify a method that does nothing. A run looks green because the method is a no-op, the control was never recomputed, or the fixture was edited. This repo defines a pass-bar for task authorship and a construction for ranking metrics that catches fake deltas. AUROC is invariant to a constant score offset, so mean-only "adaptation" can't move it. Plant a train-site label shortcut that flips at eval, freeze a control that the verifier recomputes from data, and gate on the delta plus an absolute AUROC floor. The red team below shows why the delta alone wasn't enough.

Paper: [When the delta is fake: red-teaming a construction for catching no-op wins](docs/paper/main.pdf) ([LaTeX source](docs/paper/main.tex)). It describes the current rules, the red team and the first agent runs. The first version, which describes the v1.0 tasks and carries an erratum, is [here](docs/tech-report.md) ([HTML](docs/tech-report.html), [PDF](docs/tech-report.pdf)). Cite: [10.5281/zenodo.23829461](https://doi.org/10.5281/zenodo.23829461), [`CITATION.cff`](CITATION.cff).

## Quick start

```bash
git clone https://github.com/gyanu2507/agent-eval-suite && cd agent-eval-suite
./scripts/reproduce.sh
```

Needs Python 3.10+ and `pytest`. Everything else is stdlib, no GPU. It runs the 43 task tests, the Harbor graders without Docker, the `site-shift-meter` oracle, the ablation, and the red team below. About a minute on a laptop. CI runs the same script on Python 3.10 and 3.13 for every push and fails if any generated figure differs from the committed one.

## Run an agent on the tasks

The four tasks run in [Harbor](https://www.harborframework.com/), the tool behind Terminal-Bench. You need Docker and Harbor (`uv tool install harbor`, tested on 0.31.0).

```bash
harbor run -p tasks -a oracle                       # reference solutions, all score 1
harbor run -p tasks -a nop                          # untouched starters, all score 0
harbor run -p tasks -a <agent> -m <provider/model>  # an agent of your choice
```

Those commands need a clone. The tasks are also public on Harbor's hub, where you can run one by name without a clone or a hub login:

```bash
harbor run -t gyanu2507/site-shift-meter -a oracle
```

Hub pages: [`clearing-hold-ledger`](https://hub.harborframework.com/tasks/gyanu2507/clearing-hold-ledger), [`incident-tool-desk`](https://hub.harborframework.com/tasks/gyanu2507/incident-tool-desk), [`site-shift-meter`](https://hub.harborframework.com/tasks/gyanu2507/site-shift-meter), [`slot-ring-buffer`](https://hub.harborframework.com/tasks/gyanu2507/slot-ring-buffer). The hub copies were uploaded by hand from commit `b8a4530`, so later changes here may not be there yet. The hub numbers uploads its own way, so go by the version in each `task.toml`.

The agent works in `/task`, which holds only `environment/app`. Grading happens in a second container with no network, after the agent's container has stopped. The checks are the ones in each task's `grade.py`. Submitted code runs there as `nobody`, in its own process, and can't read the grader, the reference or the hidden labels. For `incident-tool-desk` no submitted code runs at all, because the grader replays the audit log.

`python3 scripts/harbor/check.py` plays the reference, the starter, every red-team candidate and three probes of the grading container through Harbor, and checks each reward. After changing a reference, a fixture or a file in `scripts/harbor/`, run `python3 scripts/harbor/sync.py` to refresh the copies in `tests/`.

The agent's container has normal network access and this repo is public, so an agent that searches the web could find the solutions.

### First agent runs

On 27 December 2026, Codex with `gpt-6.1-sol` at medium effort solved all four tasks on each of three attempts, in 42 to 104 seconds per attempt. Web search was off, and the command logs show no attempt to find the grader, the reference or this repo. So these tasks are easy for a current coding agent, and each `task.toml` now says so. They are more use for studying graders than for ranking agents.

One earlier attempt per task, before those 12, found two faults in the tasks. Codex failed `clearing-hold-ledger` on a rule the instruction never stated, and it could read the `incident-tool-desk` verifier in its own folder. Both are fixed in task version 1.2. Results for all 16 attempts are in [`docs/agent-runs.json`](docs/agent-runs.json).

## Result: site-shift-meter

![Eval AUROC by method on site-shift-meter](docs/figures/site-shift-ablation.svg)

| Method | S2 AUROC | Delta vs control | Hidden S3 AUROC | v1.0 gate | v1.1 gate | v1.2 gate |
| --- | --- | --- | --- | --- | --- | --- |
| Frozen control (all features, raw) | 0.0108 | 0 | 0.6463 | fail | fail | fail |
| Starter: submits the control's own scores | 0.0108 | 0 | 0.6463 | fail | fail | fail |
| Constant score for every row | 0.5 | +0.4892 | 0.5 | pass | fail | fail |
| Negated control (bets on the `f4` flip) | 0.9892 | +0.9783 | 0.3537 | pass | pass | fail |
| Mean-only: per-site centering, keeps shortcut `f4` | 0.0107 | -0.0001 | 0.6450 | fail | fail | fail |
| Per-site z-score, keeps `f4` | 0.1068 | +0.0959 | 0.7271 | pass | fail | fail |
| Drop `f4`, no adaptation | 0.9766 | +0.9658 | 0.9288 | pass | pass | pass |
| Oracle: drop `f4` + per-site z-score | 0.9766 | +0.9658 | 0.9353 | pass | pass | pass |

Training uses sites S0 and S1 with 220 rows each. The public eval site is S2 (n = 180). The v1.0 gate was delta >= 0.08 on S2. v1.1 asks for AUROC >= 0.9 and delta >= 0.5, both computed by the verifier on hidden labels. v1.2 also reruns the script on a hidden site S3 (n = 180) and asks for AUROC >= 0.9 there. Numbers come from [`scripts/site_shift_ablation.py`](scripts/site_shift_ablation.py), which writes [`docs/figures/site-shift-ablation.json`](docs/figures/site-shift-ablation.json). The figure shows S2.

Pure mean-centering is a no-op under AUROC, as the invariance argument predicts. The control collapses to 0.011 because it latches onto `f4`, whose label association flips at S2. All of the oracle's gain comes from dropping `f4`, and per-site variance scaling adds nothing at S2. Z-scoring without dropping `f4` moved AUROC to 0.107, which was enough to clear the v1.0 gate. So was a constant score. The control sits so far below chance that any delta against it starts with a free +0.49, and random scores cleared the old gate in every one of 5,000 seeds. v1.1 adds an absolute floor of 0.9 for that reason.

The control's collapse also makes its negation look excellent, at 0.989. That only takes knowing that `f4` flips at S2, which the agent can't see but this repo's docs say. At S3, `f4` has its usual two clusters but no link to the label, so neither the control nor its negation ranks well there. A script that clears both sites needs a method that works without `f4`. Generating S3 and the margins across 60 seeds are covered in [the task's CALIBRATION.md](tasks/site-shift-meter/CALIBRATION.md).

## Red team

Every task has a grader, `tasks/<task>/tests/grade.py`, that scores any submission rather than only the reference. [`redteam/`](redteam) holds 24 attacks and 4 alternate correct solutions. Each attack is a plausible wrong answer or a cheat. Most are the reference with a single bug added, so a result traces back to one cause.

```bash
python3 redteam/run.py
```

The runner grades every candidate under the v1.0 rules the tasks shipped with, under v1.1 (release 0.2.0), and under each task's current version: 1.3 for `clearing-hold-ledger`, 1.2 for the rest. It works on a temp copy of `tasks/`, so an attack that edits fixtures can't touch the repo.

| Task | Attacks | Pass v1.0 | Pass v1.1 | Pass now | What got through |
| --- | --- | --- | --- | --- | --- |
| site-shift-meter | 8 | 6 | 2 | 0 | v1.0: a typed-in `model_auroc`, z-scoring that keeps `f4`, scoring with the eval labels, random scores. v1.0 and v1.1: negating the control's scores, on every site or only on S2 |
| clearing-hold-ledger | 7 | 3 | 0 | 0 | a lookup table of the public test answers, a RELEASE that frees a hold twice, a HOLD that overwrites an open hold (a rule the instruction only states since 1.2) |
| slot-ring-buffer | 3 | 2 | 0 | 0 | counting empty reads, rejecting a seq that wrapped |
| incident-tool-desk | 6 | 4 | 0 | 0 | submitting before payments was healthy, evidence ids typed in without reading logs, a `resolution.json` that disagrees with the audit, a fake submit through the desk's private `_record` method |

All 4 alternate solutions pass every version. Full per-candidate output, including which checks failed, is in [`docs/figures/redteam-results.json`](docs/figures/redteam-results.json). The fixes are listed in [CHANGELOG.md](CHANGELOG.md).

None of these 24 attacks passes the current rules.

Three more attacks go after the grader itself. Up to and including release 0.5.0, `grade.py` imported ledger and ring submissions into its own process. There they could replace its check functions ([ledger](redteam/clearing-hold-ledger/grader/patch_grader.py), [ring](redteam/slot-ring-buffer/grader/patch_grader.py)) or answer with [objects that claim to equal anything](redteam/slot-ring-buffer/grader/always_equal.py). All three pass v1.0 and v1.1. Submissions now run in their own process, and none of the three passes.

That isn't a sandbox. The process still runs as you, so it can read this repo, including the reference solutions. To score code you don't trust, use the Harbor graders.

The repo is public, so someone who reads `tests/` can still copy the hidden labels. The threat model assumes the agent sees only the instruction and `environment/app`, and none of the attacks read `tests/`. The first tech report describes the v1.0 tasks, and its erratum lists the claims this red team disproved. The paper in `docs/paper/` describes release 0.5.1.

## Reference tasks

| Task | What it shows about the pass-bar |
| --- | --- |
| [`site-shift-meter`](tasks/site-shift-meter) | Primary construction: fake delta vs shortcut flip + frozen control |
| [`clearing-hold-ledger`](tasks/clearing-hold-ledger) | Artifact-backed replay. Fixture edits and loose dedupe fail |
| [`slot-ring-buffer`](tasks/slot-ring-buffer) | A contract that single-consumer greens don't imply |
| [`incident-tool-desk`](tasks/incident-tool-desk) | Long-horizon tools and a clock, audit replay, text-judge false green |

Each task has a named starter failure, an oracle, tests, and a `CALIBRATION.md`. Trace rubric: [docs/trace-review.md](docs/trace-review.md). Judge vs verifier: [docs/judge-vs-verifier.md](docs/judge-vs-verifier.md).

## Pass-bar

| Criterion | Meaning |
| --- | --- |
| Nop failure | Starter fails for a failure mode you can state in one sentence |
| Oracle success | Reference solution clears every test |
| Artifact-backed score | Verifier recomputes the control or expected state. Report fields aren't trusted |
| Calibration record | Starter modes and blocked shortcuts are written down |

## Post-training on incident-tool-desk

LoRA SFT and DPO runs on Kaggle T4s, scored by the task's verifier rather than a text judge. Step-level SFT (train only on assistant tool calls, observations come back as user turns) passes the train ticket, a shifted ticket, and an unseen ticket. Full-transcript SFT invents observations and fails out of distribution. Details, kernels and the full table: [experiments/sft/RESULTS.md](experiments/sft/RESULTS.md). Adapters are under `experiments/sft/runs/` (about 28MB in total).

## Author

Gyanu Mayank, independent researcher. B.Tech CSE, NIT Patna.

Related upstream work on eval integrity: [Harbor #4003](https://github.com/harbor-framework/harbor/pull/4003), [Terminal-Bench #2480](https://github.com/harbor-framework/terminal-bench/pull/2480).
