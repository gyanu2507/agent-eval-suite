from __future__ import annotations

import importlib.util
from pathlib import Path

TASK = Path(__file__).resolve().parents[1]


def _grade():
    spec = importlib.util.spec_from_file_location("grade_shift", Path(__file__).with_name("grade.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.grade


def test_reference_passes_grader():
    assert _grade()(TASK / "solution/train_and_eval.py")["pass"] is True


def test_starter_fails_grader():
    assert _grade()(TASK / "environment/app/train_and_eval.py")["pass"] is False


def test_hidden_site_matches_generator():
    spec = importlib.util.spec_from_file_location("make_hidden_site", Path(__file__).with_name("make_hidden_site.py"))
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    rows, labels = gen.build()
    tests = Path(__file__).parent
    text = (tests / "hidden_eval.csv").read_text().splitlines()
    assert text[0] == "site,f1,f2,f3,f4"
    assert text[1:] == ["S3," + ",".join(f"{v:.6f}" for v in r) for r in rows]
    assert (tests / "hidden_labels.csv").read_text().split()[1:] == [str(y) for y in labels]


def test_hidden_site_stays_out_of_the_environment():
    app = TASK / "environment"
    assert not any(p.name.startswith("hidden_") for p in app.rglob("*"))
    assert "S3" not in (app / "app" / "data" / "eval.csv").read_text()


def test_reference_clears_hidden_site():
    result = _grade()(TASK / "solution/train_and_eval.py")
    assert result["checks"]["hidden_floor"] is True
    assert result["hidden_auroc"] >= 0.9
