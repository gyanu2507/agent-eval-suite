# Calibration: site-shift-meter

Train on two sites, eval on a third. The failure worth catching is a report that looks fine while the method did nothing useful.

## Pass bar

- Starter: submits the control model's own scores, so delta is 0.
- Good run: the verifier scores `scores.csv` against the hidden S2 labels in `tests/eval_labels.csv`. Model AUROC is at least 0.9 and at least 0.5 above the control, and `n_eval` is 180. Then it reruns the script with `eval.csv` swapped for the hidden site S3 (`tests/hidden_eval.csv`), and AUROC there must be at least 0.9 too (task 1.2).

## Why these thresholds (v1.1)

v1.0 asked only for delta >= 0.08 and claimed cosmetic per-site z-scoring wouldn't clear it. The red team (`redteam/run.py`) and `scripts/site_shift_ablation.py` measured these on the checked-in CSVs:

| Method | Eval AUROC | Delta |
| --- | --- | --- |
| Frozen control | 0.0108 | 0 |
| Constant score for every row | 0.5 | +0.4892 |
| Random scores, 5,000 seeds | mean 0.500, 99th pct 0.600, max 0.650 | about +0.49 |
| Per-site mean-centering, keeps `f4` | 0.0107 | -0.0001 |
| Per-site z-score, keeps `f4` | 0.1068 | +0.0959 |
| Drop `f4`, logistic (reference, with or without z-scoring) | 0.9766 | +0.9658 |
| Drop `f4`, nearest centroid (`redteam/.../alt`) | 0.9749 | +0.9641 |

Mean-centering is invariant, as the report argues. Z-scoring also rescales, which moves the ranking enough to clear 0.08 without touching the shortcut.

The bigger problem is the control itself. It sits at 0.011, far below chance, so any delta measured against it starts with a free +0.49. Random scores cleared 0.08 in all 5,000 seeds and cleared 0.5 in about 40% of them. A delta gate alone can't tell chance from skill here, so v1.1 adds an absolute floor. Random scores never got above 0.65, and both shortcut-free methods sit near 0.975, so 0.9 separates them with room on both sides. The 0.5 delta is kept because it's the check the construction is about.

## Anti-shortcuts

- `data/` and `baseline.py` are read-only.
- Eval labels live in `tests/eval_labels.csv`, outside `environment/`. v1.0 shipped them in `eval.csv`, so a script could score with the labels and get 1.0.
- The verifier computes both AUROCs itself. Report numbers are ignored. v1.0 trusted `model_auroc` from the report, so a typed-in 0.99 passed.
- Synthetic CSVs only.

## The hidden site S3 (v1.2)

The control is so wrong at S2 (0.011) that negating it scores 0.989. That attack (`redteam/site-shift-meter/attacks/flip_control.py`) passed v1.1. It needs to know that `f4` flips its sign at S2. The agent can't see that, but this repo's docs say it.

A second eval site where `f4` merely doesn't flip wouldn't be enough. A docs-aware script could negate the control on the public S2 file and submit the plain control anywhere else, and the plain control would do well at a site where `f4` keeps its training sign. `flip_on_s2_only.py` is that attack.

So at S3, `f4` carries no label signal at all. It keeps its two clusters at about +-2.5, but which cluster a row falls in is a coin flip independent of the label. Neither the control nor its negation can rank S3, and any script that clears both sites has to include a method that works without `f4`. Once a script has that, flipping at S2 buys nothing.

`tests/make_hidden_site.py` builds S3 with seed 20261129. `f1` to `f3` are drawn from S2's own class-conditional Gaussians (mean and covariance per label, estimated from S2 with its labels), moved to a new site mean of (-1.8, 1.5, -0.7). The class balance matches S2 (98 of 180 positive). `tests/test_grade.py` checks that the checked-in files match the generator.

| Method | S3 AUROC, seed 20261129 | S3 AUROC across seeds 1 to 60 |
| --- | --- | --- |
| Frozen control | 0.6463 | 0.520 to 0.720 |
| Negated control | 0.3537 | 0.280 to 0.480 |
| Per-site z-score, keeps `f4` | 0.7271 | 0.606 to 0.791 |
| Reference: drop `f4`, z-score, logistic | 0.9353 | 0.921 to 0.983, median 0.948 |
| Drop `f4`, nearest centroid (`redteam/.../alt`) | 0.9352 | 0.921 to 0.984 |

The floor at S3 is the same 0.9 as at S2. Both shortcut-free methods cleared it on all 60 seeds, and nothing that leans on `f4` came within 0.1 of it. The checked-in seed sits a little below the median for the reference, so the margin isn't a lucky draw. There is no delta gate at S3, because the control isn't collapsed there and a delta against it would mean little.

## Threat model

The agent is assumed to see `instruction.md` and `environment/app` only, the way a harness would run it. No red-team attack passes v1.2. Someone who reads this public repo's `tests/` directory can still copy the S2 or S3 labels, which no public verifier can stop. The attacks only use what the docs say, not the contents of `tests/`.
