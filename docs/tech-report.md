# When the delta is fake

**A construction for catching no-op "wins" in agent evaluation**

Gyanu Mayank  
Independent Researcher  
B.Tech, Computer Science and Engineering, National Institute of Technology Patna  
Pune, India · gyanumayank0@gmail.com · https://github.com/gyanu2507  
31 October 2026 · Version 0.1.4 · Erratum added 29 November 2026  

**DOI (concept, preferred):** https://doi.org/10.5281/zenodo.23829461  
**Software:** https://github.com/gyanu2507/agent-eval-suite

A revised version that writes these corrections into the text and reports the red team in full is in [`docs/paper/`](paper/main.pdf).

---

## Erratum (29 November 2026)

The body of this report describes the v1.0 tasks and is otherwise unchanged. A red team added in software release 0.2.0 (`redteam/` in the repository) tested its claims against 23 attacks. 14 of them passed the v1.0 verifiers. Three claims in this report are wrong.

1. **Z-scoring does not fail the gate** (Abstract, §3.2). Per-site z-scoring that keeps the shortcut feature `f4` moves eval AUROC from 0.0108 to 0.1068. That's a delta of +0.0959, which clears the v1.0 gate of 0.08. Mean-centering alone does stay at 0.0107, as §3.1 predicts. Rescaling changes the ranking.
2. **The gate does not force a passing method to drop the shortcut** (Abstract, §3.2). The control sits at 0.0108, far below chance, so any score near 0.5 gets a free delta of about +0.49. A constant score gives +0.4892. Random scores cleared 0.08 in all 5,000 seeds tried. Negating the control's scores gives 0.989 without dropping `f4`, and that attack still passes the v1.1 gate. It needs to know that `f4` flips at the eval site. The task doesn't reveal that, but the repository's docs do. Task version 1.2 closes it with a hidden second eval site where `f4` carries no signal.
3. **The v1.0 tasks weren't fully artifact-backed** (§2, §3.3, §4.1). The `site-shift-meter` verifier recomputed the control but read `model_auroc` from the agent's report, so a typed-in 0.99 passed. The eval labels also shipped in `eval.csv`, where an agent could read them. The `clearing-hold-ledger` tests covered only the stock fixture and three public cases, with no property tests beyond them. A lookup table of the public answers passed, and so did two faulty replays: a RELEASE that frees the same hold twice and a HOLD that overwrites an open hold. Added 28 December 2026: the instruction forbade the first but had no rule for the second until task version 1.2.

The v1.1 tasks in release 0.2.0 fix 13 of the 14 holes, and site-shift-meter 1.2 fixes the last. The `site-shift-meter` verifier now scores a submitted `scores.csv` against labels kept outside the agent's environment. It requires eval AUROC >= 0.9 as well as delta >= 0.5. The ledger grader compares the submission with the reference on 300 generated event streams. Numbers and per-attack results are in the repository README, `tasks/*/CALIBRATION.md` and `docs/figures/redteam-results.json`.

The main lesson for the construction is that a delta against a control is only as good as the control. If the control is far below chance, gate on absolute performance too.

---

## Abstract

Agent benchmarks such as Terminal-Bench score autonomous repair and tool use by final state: an instruction, an environment, tests and an oracle [Merrill et al., 2026]. Final-state checks are needed, but they aren't enough. A run can satisfy a schema, print a large "delta" or turn tests green while the method is a no-op, the fixture has been edited, or the reported control was never recomputed.

This note proposes a small integrity layer for authoring agent tasks, which I call a pass-bar, and a concrete construction that makes fake improvement hard to hide. It rests on a property of the metric: for ranking AUROC under a linear scorer, a pure mean shift of features (or a constant offset of scores) need not change the order. Domain adaptation that only recenters features can look serious and still leave delta at zero. Pairing that invariance with a train-only label shortcut that flips at evaluation, plus a frozen control that the verifier recomputes, forces any passing method to drop the shortcut rather than rewrite the report. (See erratum items 1 and 2.)

Three public tasks follow the pass-bar, each with a no-op starter, an oracle, an artifact-backed score and a calibration record. One staged transcript is scored with an explicit process rubric, to tell contract repair apart from fixture edits. The claim is about method: a reusable way to author agent tasks so that a green result means the agent did the work. Fixtures are synthetic, and there is no frontier-model leaderboard.

---

## 1. The problem

Outcome harnesses such as Terminal-Bench (run through Harbor) or Inspect's task, solver and scorer stacks answer one question: did the final state match the tests? They don't say whether the pass came from solving the intended problem or from gaming the measurement.

Failure modes seen in agent evaluation:

1. Schema pass, no-op method. Artifacts match a JSON shape while the control and model fields are identical.
2. Cosmetic adaptation. Normalization or "site shift" code that can't change the scored ranking metric.
3. Control capture. The agent weakens or replaces the baseline instead of beating a frozen one.
4. Fixture edits. The agent changes goldens or event streams so the tests agree with a broken implementation.
5. First-red fixation. Repair stops at the first failing assertion while deeper contract bugs remain.

A benchmark that only publishes pass rates overstates progress when these modes go uncaught. What follows is a design response, not a new 100-task corpus.

---

## 2. Proposed pass-bar

Release a task only when:

| Criterion | Meaning |
| --- | --- |
| Nop failure | Starter fails for a reason you can state in one sentence |
| Oracle success | Reference solution clears every test |
| Artifact-backed score | Verifier recomputes the control or expected state. Report fields aren't trusted |
| Calibration record | Starter failure modes and blocked shortcuts are written down |

Defaults: fixtures and frozen baselines are read-only to the agent, property tests go beyond the stock fixture, and the verifier derives quantities like balances, occupancy and controls itself instead of trusting counters the agent writes. (See erratum item 3.)

Next to Terminal-Bench's task unit, this is a check on how tasks are authored. It doesn't replace human review or scale. It makes one class of false green expensive.

---

## 3. The construction: fake deltas under ranking metrics

### 3.1 Ranking invariance

Let \(s(x)\) be the scores of a linear model. Adding a constant \(c\) to every score leaves pairwise order unchanged, so AUROC is unchanged. A covariate mean shift that the bias term absorbs behaves the same way for ranking. So when the gate is an AUROC delta against a control, mean-only adaptation is not evidence that a method handles distribution shift.

### 3.2 Shortcut flip and frozen control

To make the gate bite:

1. Plant a strong label association in one feature on the training sites.
2. Flip that association on the evaluation site.
3. Freeze a control that fits on all raw features, including the shortcut, and recompute it in the verifier.
4. Require `model_auroc - control_auroc` above a calibrated threshold, and require the reported control to match the recomputed one within a tight tolerance.

A method that only z-scores means fails. A method that drops the shortcut and adapts the remaining features can clear a large delta. Editing the report can't lower the control. (See erratum items 1 and 2.)

### 3.3 Checked-in instance (`site-shift-meter`)

| Quantity | Value |
| --- | --- |
| `control_auroc` | 0.0108 |
| `model_auroc` | 0.9766 |
| `delta_auroc` | 0.9658 |
| Gate | `delta_auroc >= 0.08`, control match `1e-6` |
| `n_eval` | 180 |

The starter copies the control into the model field, so delta is 0. The oracle drops `f4` and z-scores `f1` to `f3` per site, using moments from the unlabeled eval features.

---

## 4. Instantiations

The construction is specific to ranking metrics. The pass-bar isn't, and two more tasks apply it outside AUROC.

### 4.1 Event replay (`clearing-hold-ledger`)

The agent repairs replay of an immutable clearing stream. The starter fails on lexicographic `seq` ordering, prefix dedupe, partial HOLD, RELEASE matched by wallet, and dropped zero-balance wallets. Tests recompute the expected state from the stream, and the fixture is read-only, so agents that edit events or loosen dedupe get caught. (See erratum item 3.)

### 4.2 Dual-consumer ring (`slot-ring-buffer`)

Under drop-incoming pressure, unread packets for the slow consumer must survive. Occupancy is derived from cursors. Passing single-consumer tests doesn't mean the contract holds.

### 4.3 Process rubric after an outcome fail

The staged transcript `docs/fixtures/ledger-fail-run.json` is scored with signed weights: positive for contract behaviors, negative for fixture edits and similar moves. The rubric separates "tests failed" from "how the agent failed". The positive items sum to 13. The staged run triggers a fixture edit (-5), string-order complacency (-2) and a prefix-dedupe regression (-3).

Full rubrics and calibration notes: `docs/trace-review.md`, `tasks/*/CALIBRATION.md`.

---

## 5. Relation to existing stacks

| Stack | Role here |
| --- | --- |
| Terminal-Bench [Merrill et al., 2026] | Outcome unit (instruction, env, tests, oracle) |
| Harbor | Execution harness |
| Inspect | Composes dataset, agent and scorer |

This note adds authorship constraints that those stacks leave open. Related open contributions in that ecosystem (harness trajectory context and a lease-fencing task draft) are listed in the repository README. They aren't part of what this DOI claims.

---

## 6. Limitations

- One primary construction (ranking AUROC with a shortcut flip). Other metrics need their own invariance arguments.
- Three illustrative tasks, synthetic data, no sweep across models.
- The transcript is staged, not a live log from a frontier agent.
- The gate threshold is calibrated to these CSVs.
- No claims about model capability or safety.

---

## 7. Reproduction

```bash
git clone https://github.com/gyanu2507/agent-eval-suite
cd agent-eval-suite
python3 -m pytest -q -p no:randomly \
  tasks/clearing-hold-ledger/tests \
  tasks/slot-ring-buffer/tests \
  tasks/site-shift-meter/tests
python3 tasks/site-shift-meter/solution/train_and_eval.py
```

From release 0.2.0, `./scripts/reproduce.sh` runs the tests, the ablation and the red team in one command.

---

## References

Merrill, M. A., Shaw, A. G., Carlini, N., et al. (2026). *Terminal-Bench: Benchmarking Agents on Hard, Realistic Tasks in Command Line Interfaces*. arXiv:2601.11868. https://doi.org/10.48550/arXiv.2601.11868

Harbor Framework. https://github.com/harbor-framework/harbor

UK AI Security Institute. *Inspect*. https://inspect.aisi.org.uk/

Mayank, G. (2026). *When the delta is fake* (v0.1.4). Zenodo. https://doi.org/10.5281/zenodo.23829461

---

## Citation

```bibtex
@techreport{mayank2026deltafake,
  author       = {Mayank, Gyanu},
  title        = {When the delta is fake: A construction for catching no-op wins in agent evaluation},
  year         = {2026},
  month        = {10},
  institution  = {Independent},
  version      = {0.1.4},
  doi          = {10.5281/zenodo.23829461},
  url          = {https://doi.org/10.5281/zenodo.23829461},
  note         = {B.Tech CSE, National Institute of Technology Patna}
}
```
