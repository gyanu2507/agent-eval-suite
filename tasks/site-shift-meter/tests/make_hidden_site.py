#!/usr/bin/env python3
"""Generate the hidden eval site S3 for task 1.2. Seeded, stdlib only.

S3 exists to catch methods that bet on how f4 behaves at eval. At S2, f4's
link to the label flips. At S3 it has none: f4 keeps the bimodal +-2.5 shape
it has on the training sites, but its sign is a coin flip independent of the
label. The control and its negation both rely on f4, so neither ranks S3
well. A script that passes both sites needs a method that works without f4.

f1 to f3 copy S2's difficulty. The class-conditional mean and covariance of
(f1, f2, f3) are estimated from S2 with its labels, the class means are moved
to a new site offset, and rows are sampled from those Gaussians.

Writes tests/hidden_eval.csv (no labels) and tests/hidden_labels.csv. Run it
again only to rebuild those files. The output is identical for a given seed.
"""

from __future__ import annotations

import csv
import random
from pathlib import Path

__test__ = False  # a generator, not tests (pytest-relaxed collects every public function)

TESTS = Path(__file__).resolve().parent
APP = TESTS.parent / "environment" / "app"
SEED = 20261129
N = 180
POS_RATE = 98 / 180  # same class balance as S2
SITE_MEAN = (-1.8, 1.5, -0.7)  # S0/S1 sit near 0, S2 near (2.1, -1.6, 0.7)
F4_MODE, F4_SD = 2.5, 0.3


def _s2_rows() -> tuple[list[list[float]], list[int]]:
    with (APP / "data" / "eval.csv").open() as f:
        xs = [[float(r[c]) for c in ("f1", "f2", "f3")] for r in csv.DictReader(f)]
    with (TESTS / "eval_labels.csv").open() as f:
        ys = [int(r["label"]) for r in csv.DictReader(f)]
    return xs, ys


def _mean(rows: list[list[float]]) -> list[float]:
    return [sum(r[j] for r in rows) / len(rows) for j in range(len(rows[0]))]


def _cov(rows: list[list[float]], mu: list[float]) -> list[list[float]]:
    d, n = len(mu), len(rows)
    return [[sum((r[i] - mu[i]) * (r[j] - mu[j]) for r in rows) / (n - 1) for j in range(d)] for i in range(d)]


def _cholesky(a: list[list[float]]) -> list[list[float]]:
    d = len(a)
    low = [[0.0] * d for _ in range(d)]
    for i in range(d):
        for j in range(i + 1):
            s = sum(low[i][k] * low[j][k] for k in range(j))
            low[i][j] = (a[i][i] - s) ** 0.5 if i == j else (a[i][j] - s) / low[j][j]
    return low


def build(seed: int = SEED) -> tuple[list[list[float]], list[int]]:
    xs, ys = _s2_rows()
    s2_mean = _mean(xs)
    classes = {}
    for y in (0, 1):
        rows = [x for x, label in zip(xs, ys) if label == y]
        mu = _mean(rows)
        shifted = [m - s + t for m, s, t in zip(mu, s2_mean, SITE_MEAN)]
        classes[y] = (shifted, _cholesky(_cov(rows, mu)))

    rng = random.Random(seed)
    n_pos = round(N * POS_RATE)
    labels = [1] * n_pos + [0] * (N - n_pos)
    rng.shuffle(labels)
    out = []
    for y in labels:
        mu, low = classes[y]
        z = [rng.gauss(0, 1) for _ in mu]
        f123 = [mu[i] + sum(low[i][k] * z[k] for k in range(i + 1)) for i in range(3)]
        f4 = rng.choice((-1, 1)) * F4_MODE + rng.gauss(0, F4_SD)  # independent of y
        out.append(f123 + [f4])
    return out, labels


def main() -> None:
    rows, labels = build()
    with (TESTS / "hidden_eval.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["site", "f1", "f2", "f3", "f4"])
        w.writerows([["S3"] + [f"{v:.6f}" for v in r] for r in rows])
    with (TESTS / "hidden_labels.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["label"])
        w.writerows([[y] for y in labels])
    print(f"wrote {len(rows)} S3 rows, {sum(labels)} positive")


if __name__ == "__main__":
    main()
