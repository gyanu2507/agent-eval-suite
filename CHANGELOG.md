# Changelog

## 0.5.1 (2026-12-28)

Closes the hole in the local graders that 0.5.0 listed as open. clearing-hold-ledger moves to 1.3 and slot-ring-buffer to 1.2. Their instructions and checks are the same, and so are the counts for the 24 attacks.

- `grade.py` for the ledger and the ring runs a submission in its own process and compares plain values. It used to import the submission, which could then replace the check functions, overwrite the reference before it was loaded, end the grader with exit code 0, or (ring only) return objects that claim to equal anything. `tests/test_grade.py` has a test for each.
- `redteam/<task>/grader/` holds three attacks on the grader itself, counted apart from the other 24. All three pass 1.0 and 1.1, and none passes now. Two are the probes named `patch_grader.py`. The third is a stronger version of `always_equal.py`.
- `redteam/run.py` grades every candidate in a fresh process, so a submission that patches an old grader can't affect the next result. It grades the four tasks side by side.
- A submission that left a child process behind made the grader wait forever. The Harbor graders had this too. The worker in `isolate.py` now keeps its own deadline.
- This is not a sandbox. A local submission still runs as you and can read the reference solutions. Use the Harbor graders for code you don't trust.
- The paper describes this release and adds a lesson about it. The hub copies are uploaded from commit `b8a4530`.

## 0.5.0 (2026-12-28)

The four tasks now run in Harbor, so an agent can be pointed at them. The first agent runs found rules missing from two instructions, and both tasks move to 1.2. No check and no red-team result changes.

- Each task has an agent image, a separate grading image, a `solve.sh` and Harbor settings in `task.toml`. The task version moves to `[task]`, because Harbor reads a top-level `version` as its file format.
- `tests/harbor_grade.py` applies the checks from `grade.py` to the files an agent leaves behind. Submitted code runs as `nobody` in its own process, on a copy without symlinks, and leftover processes are killed before the reward is written.
- `scripts/harbor/check.py` grades all 42 candidates through Harbor: 4 references, 4 starters, 4 alternate solutions, 24 attacks and 6 new probes that go after the grader itself. CI runs it.
- Known hole in `grade.py`, found while doing this: it loads ledger and ring submissions into its own process, so a submission can replace the check functions and pass. The Harbor graders reject this. The two probes named `patch_grader.py` show it.
- The tasks are public on [Harbor's hub](https://hub.harborframework.com/tasks/gyanu2507/site-shift-meter) as `gyanu2507/<task>`, uploaded from commit `03bf78c`.
- clearing-hold-ledger 1.2: the instruction now states rules that the generated streams test and 1.1 left out, such as a HOLD on a key that is still held being a no-op. The first agent run failed on that one. The red team had counted breaking it as a bug (`hold_key_reuse`), though the instruction never ruled it out. Reference and grader are unchanged. The task's CALIBRATION.md lists every reading that lost points.
- Paper: now describes this release. It adds a section on the first agent runs, a lesson about grading fair readings of an instruction, and the known hole in `grade.py`. It also corrects the 0.4.0 text, which called `hold_key_reuse` a "real bug" without saying that the instruction had no rule for it. The first report's erratum says the same. The attack counts are unchanged.
- `docs/agent-runs.json` has the result of each of the 16 agent attempts.
- `CITATION.cff` had an `institution` field in the wrong format, so it failed validation. It passes now.
- incident-tool-desk 1.2: `verifier.py` moves from the agent's folder to `tests/`, because the first agent to run the task read it before writing its policy. The instruction states the rules only that file had shown. The checks are unchanged.
- All four tasks are now labelled `easy` in `task.toml`. Three were labelled `hard` and one `medium` before any agent had played them. Codex with `gpt-6.1-sol` then passed all 12 attempts on the fixed versions, in under two minutes each.
- incident-tool-desk's instruction now says where `artifacts/` goes, which is where `run_desk.py` already writes it.

## 0.4.0 (2026-12-18)

A revised paper and CI. Task rules and results are unchanged.

- Paper: `docs/paper/main.tex` and `main.pdf` revise the tech report for arXiv. The erratum's corrections are written into the text, the red team and the fourth task (`incident-tool-desk`) are covered, and a related-work section is added. The first report stays in `docs/` with its erratum and now points to the paper.
- CI: GitHub Actions runs `scripts/reproduce.sh` on Python 3.10 and 3.13 and fails if the regenerated figures differ from the committed ones.

## 0.3.0 (2026-11-29)

Closes the last open red-team hole. site-shift-meter moves to task version 1.2. The other tasks stay at 1.1.

site-shift-meter
- New hidden eval site S3 (`tests/hidden_eval.csv`, `tests/hidden_labels.csv`), generated with a fixed seed by `tests/make_hidden_site.py`. `f1` to `f3` follow S2's class-conditional distribution at a new site mean. `f4` keeps its two clusters but carries no label signal.
- The grader's 1.2 rules run the 1.1 checks, then rerun the script with `eval.csv` swapped for S3 and require AUROC >= 0.9 there. The instruction now says the script is rerun on an unseen site.
- Negating the control's scores (0.989 at S2) scores 0.354 at S3 and fails. So does a new attack, `flip_on_s2_only`, which negates only on the public S2 file and submits the plain control elsewhere (0.646 at S3). Both shortcut-free methods score about 0.935 at S3 and cleared 0.9 on all 60 seeds tried.
- `scripts/site_shift_ablation.py` reports S3 AUROC for every method and adds the negated control as a row.

Red team
- 24 attacks: 15 pass 1.0, 2 pass 1.1, none pass the current rules.
- `run.py` grades each candidate under 1.0, 1.1 and the task's current version from `task.toml`. `redteam-results.json` replaces `failed_checks_v1.1` with `current_version`, `current` and `failed_checks_current`.

## 0.2.1 (2026-11-29)

An erratum for the tech report and a wording pass. No task rules or results change.

- The tech report (`docs/tech-report.md`, `.html`, `.pdf`) gets a dated erratum listing three claims the red team disproved, plus a wording pass. Its version stays 0.1.4. The other docs got the same wording pass, and the README intro now names the AUROC floor next to the delta gate.
- Wording pass on the `instruction.md` files for clearing-hold-ledger, incident-tool-desk and slot-ring-buffer. The rules and outputs are the same, so the tasks stay at 1.1. The SFT prompts in `experiments/sft/` keep the old incident-desk wording, because the checked-in adapters were trained on it.
- Docstring and comment cleanups, and `scripts/site_shift_ablation.py` now says how many methods it runs.

## 0.2.0 (2026-11-09)

Red team and verifier fixes. Every task moves from version 1.0 to 1.1 in its `task.toml`. The tech report (DOI 10.5281/zenodo.23829461) describes the 1.0 tasks and isn't changed.

### Added

- `tasks/<task>/tests/grade.py` for all four tasks. Each one grades any submission, under the 1.0 or the 1.1 rules.
- `redteam/`: 23 attacks, 4 alternate correct solutions, and `run.py`, which grades all of them under both rule sets. 14 attacks passed 1.0. 1 passes 1.1.
- `scripts/reproduce.sh` runs the red team after the tests.

### Changed

site-shift-meter
- Eval labels moved out of `eval.csv` into `tests/eval_labels.csv`, so the agent no longer sees them. In 1.0 a script could score with the labels.
- The submission writes `artifacts/scores.csv`, one score per eval row, and `report.json` shrinks to `n_eval`, `method` and `notes`. The verifier computes both AUROCs itself. 1.0 read `model_auroc` from the report, so a typed-in 0.99 passed.
- Gate is now AUROC >= 0.9 and delta >= 0.5. 1.0 asked for delta >= 0.08 only. Because the control sits at 0.011, a constant score already gave +0.489 and random scores cleared 0.08 every time. Z-scoring that keeps the `f4` shortcut scored +0.096 and cleared it too.
- `baseline.py` gains `control_scores()` and `load_labels()`, and `load_csv()` accepts a file without labels. The control's numbers are unchanged.
- The verifier checks that `data/` and `baseline.py` are unchanged.

clearing-hold-ledger
- The grader compares the submission with the reference on 300 generated event streams and pins the fixture's SHA-256. 1.0 had only public cases, so a lookup table passed, along with a double-release bug and a hold-key overwrite bug.
- CALIBRATION.md claimed hidden property tests that didn't exist in 1.0. They exist now.

slot-ring-buffer
- The grader replays 500 random write/read sequences against the reference, including seq wrap. This catches a ring that counts empty reads and one that rejects a wrapped seq.

incident-tool-desk (`verifier.py`)
- Only the documented tools may appear in the audit.
- payments must be healthy when `submit_resolution` runs. 1.0 only checked the end state.
- `resolution.json` must match the submit recorded in the audit.
- Every evidence id must come from a `get_logs` result earlier in the audit.
- The ticket id is checked, and there must be exactly one submit.

### Known open

- site-shift-meter: negating the control's scores passes (AUROC 0.989). It needs to know that `f4` flips at S2, which the agent can't see but this repo's docs state. A second hidden eval site where `f4` doesn't flip would close it.
