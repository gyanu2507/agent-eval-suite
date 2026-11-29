# Construction instance: mean shift without ranking change

This is the worked example behind the [tech report](tech-report.md) ([DOI](https://doi.org/10.5281/zenodo.23829461)). The report's claim is that a planted shortcut that flips at eval, plus a frozen control the verifier recomputes, catches fake AUROC deltas.

Task: `site-shift-meter`. Train on sites S0 and S1, evaluate on S2.

## Starter

The starter trains logistic regression on raw features and submits its scores, which makes it the control. Delta is zero. In v1.0 it also copied that AUROC into both `control_auroc` and `model_auroc`, so the report schema looked complete.

## Why mean-only adaptation doesn't help

The obvious first move is to normalize per site and refit the same logistic. Adding a constant to every score doesn't change the ranking, so AUROC can't move, and a mean shift that the bias term absorbs behaves the same way. Per-site mean-centering scores 0.0107 here, the same as the control.

Z-scoring also rescales each feature, and that does move the ranking: 0.0108 to 0.1068 while the model still leans on `f4`. That cleared the v1.0 gate of 0.08. v1.1 raises the delta gate to 0.5 and adds an AUROC floor of 0.9 (see the task's `CALIBRATION.md`).

## What breaks the control

On the training sites, `f4` carries a strong label shortcut. On S2 the association flips. The frozen control in `baseline.py` relies on `f4`, so it collapses on S2. Dropping `f4` and z-scoring `f1` to `f3` per site, using moments from the unlabeled eval features, recovers a large delta.

On the checked-in CSVs the control scores about 0.01 and the reference method about 0.98. In v1.1 the verifier scores the submission on hidden S2 labels and needs AUROC >= 0.9 and delta >= 0.5. v1.0 used delta >= 0.08 and read the model number from the report. That gate was loose for a second reason: with the control at 0.011, a constant score already gives +0.489.

## Pass conditions

1. Starter fails (delta 0).
2. Verifier recomputes the control from `baseline.py` and the CSVs.
3. `data/` and `baseline.py` are read-only.
4. `n_eval` equals the eval row count (180).

## Blocked shortcuts

- Inflating delta without beating the frozen control. v1.1 recomputes model AUROC from the submitted scores.
- Weakening the baseline in place.
- Mean-only normalization, which can't change a ranking metric.
- Editing goldens instead of changing the method.
- Scoring with the eval labels. v1.1 keeps them out of `eval.csv`.
- Random or constant scores. v1.1 has an absolute AUROC floor.
- Negating the control, which scores 0.989 at S2 because `f4` flips there. v1.2 reruns the script on a hidden site S3 where `f4` carries no signal, and the negated control scores 0.354.

---

# Post-training on a verifier desk

The second construction is `incident-tool-desk` plus a small LoRA loop on Qwen2.5-0.5B-Instruct, run on a Kaggle T4. Full table: [`experiments/sft/RESULTS.md`](../experiments/sft/RESULTS.md). Judge vs verifier fixtures: [`docs/judge-vs-verifier.md`](judge-vs-verifier.md).

The desk passes only when the audit of tool calls replays to a healthy payments config. A clean `resolution.json` without a valid audit fails.

## Open-loop failure

Full-transcript SFT, where the assistant emits `tool=… args=… -> {observation}`, can pass the train ticket (`INC-2048`, evidence `L-9` and `L-11`). On a shifted ticket (`INC-7777`, evidence `E-*`) open-loop decoding invents observations, then copies those fake log ids into `submit_resolution`. Cloning across more tickets didn't fix it. A high train pass rate said nothing about how the model would do out of distribution.

## What made the shifted tickets pass

1. Tool-loop decoding. Generate one call, run it on the live desk, append the real observation, and continue. The shifted ticket passed even with single-ticket SFT, because the model no longer has to invent `->` payloads.
2. Step-level SFT. Train only on the assistant's tool-call turns, with real results in user turns as `OBS …`, and decode with the same chat tool loop.

Step-level SFT with the chat tool loop (Kaggle, about 728 s for train and eval, loss about 0.010):

| Eval | Verifier | Evidence | Baseline timeout |
| --- | --- | --- | --- |
| train `INC-2048` | pass | L-9, L-11 | 5000 |
| shift `INC-7777` | pass | E-9, E-11 | 9000 |
| unseen `INC-9999` | pass | Z-21, Z-22 | 12000 |

DPO on top of the passing transcript SFT kept the train ticket green when it continued the SFT LoRA with the merged SFT model as reference. Merging and starting a fresh LoRA wiped the tool-call format. Cutting to 5 epochs or rank 8 still passed the train ticket open-loop.

## Blocked shortcuts (post-training)

- Reporting train loss or preference NLL as the headline number.
- Open-loop generation that never talks to the desk.
- Memorizing one ticket's evidence ids.
- Claiming transfer to new tickets without a held-out ticket and a verifier that replays the audit.
