# SFT mini-study (cloud)

Trajectories from `incident-tool-desk` for a small post-training loop. The full torch stack is too much for an 8 GB Mac, so train on Colab, Kaggle or another cloud GPU.

## Data

Single-ticket export (used by the early smoke runs):

```bash
python3 experiments/sft/export_trajectories.py
```

Multi-scenario export (varied ticket ids and log-id prefixes):

```bash
python3 experiments/sft/build_multi_scenario.py
```

Step-level export (each assistant turn is one tool call, and each user turn is `OBS …` with the real desk result):

```bash
python3 experiments/sft/build_step_sft.py
```

Writes `experiments/sft/data/`:

- `oracle.jsonl`: single-ticket positive demos
- `multi_oracle.jsonl`: 8 train tickets with distinct evidence id prefixes
- `step_oracle.jsonl`: per-step SFT rows, with no invented observations in assistant turns
- `scenario_shift.json`, `scenario_unseen.json`: held-out tickets (`INC-7777`, `INC-9999`)
- `starter.jsonl`, `premature.jsonl`: rejected traces for DPO

To decode against the live desk, use `experiments/sft/tool_loop_eval.py` (chat mode for the step-level adapter).

## Train (cloud GPU)

```bash
# on a machine with GPU + torch
pip install 'transformers>=4.44' 'trl>=0.9' datasets accelerate peft
python3 experiments/sft/train_sft_lora.py \
  --train experiments/sft/data/oracle.jsonl \
  --eval experiments/sft/data/held_out_prompt.json \
  --out experiments/sft/runs/sft-lora
```

Optional DPO (oracle as chosen, premature or starter as rejected):

```bash
python3 experiments/sft/train_dpo_lora.py \
  --chosen experiments/sft/data/oracle.jsonl \
  --rejected experiments/sft/data/premature.jsonl \
  --out experiments/sft/runs/dpo-lora
```

## Report template

After a run, fill `experiments/sft/RESULTS.md`:

| Run | Env verifier pass rate | Notes |
| --- | --- | --- |
| base model | | |
| SFT-LoRA | | |
| DPO-LoRA (optional) | | |

Ablations to try: train steps, LoRA rank, and whether premature traces count as rejected.
