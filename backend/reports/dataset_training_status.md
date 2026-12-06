# Dataset and Training Status

Date: 2026-12-06

## Verified data

- Preserved all **617** top-level approved raw records. The 220 nested Python
  batches remain excluded (`0` included).
- Approval evidence reconciles to:

  | Subject | Approved | Needs review | Rejected |
  |---|---:|---:|---:|
  | Python | 14 | 27 | 0 |
  | Java | 899 | 28 | 13 |
  | DSA | 34 | 2 | 0 |

- Used 332 additional Java records with existing `APPROVED` audit evidence and
  provenance. Two audit-approved rows remain out of Q&A processing due to
  content holds: `java_0f048870f8a4` and `java_ff3ee659270c`. Java therefore
  has 897 processed records (565 raw + 332 additions), not 899.
- Verified processed counts: Python 14, Java 897, DSA 34, C 1, C++ 3; **949
  total**. No questions or answers were fabricated or rewritten. Each derived
  record carries its approval and source-file evidence.

## Processed data and splits

- Per-subject clean files: `backend/data/processed/verified_qa/`; consolidated
  file: `backend/data/processed/verified_qa/all.jsonl`.
- New source-file-aware split set:
  `backend/data/training/verified_qa_splits/`.
- Splits: **757 train / 96 validation / 96 test**. Related question/answer
  groups and records from the same source file are held in one split. The
  generator checked that source-file groups do not overlap across splits.
  Repository URLs can recur because distinct files from a repository are
  separate source units; this is not a repository-held-out evaluation.
- Subject distribution is uneven: train has Java 719, DSA 34, C 1 and C++ 3;
  validation has Java 82 and Python 14; test has Java 96. Python's approved
  records all cite one source file, so keeping that file together leaves no
  Python training records. DSA, C and C++ have no validation/test records.
- The previous `approved_qa_splits` (617 records) were left intact.

## Baseline and checkpoint

- Tokenizer: existing BPE tokenizer, vocabulary 8,000; model vocabulary
  matched. Training used the existing 2-layer, 64-dimensional Transformer,
  128-token blocks, batch size 8, one epoch, CPU. Pretraining text was not
  mixed in. This is next-token language-model training over formatted Q&A, not
  a semantic evaluator or a production-ready chat model.
- Run: `20261206T184029Z`. Train loss **7.3421**, validation loss **6.3623**,
  test loss **6.3783**, test perplexity **588.94**.
- Checkpoint and matching tokenizer saved at
  `backend/checkpoints/qa_baseline_20261206T184029Z/`.
- Loaded the checkpoint with `PrepZioInference` and generated output. The
  sample was non-empty but incoherent:
  ```text
  .o..
  : h:`, k).
  .
  ) =`a::
  `
  :` |
   h. h k** (ii k
  ```
- **Conclusion:** checkpoint loading and generation work, but the output is
  not suitable for interview use. The scores are a small baseline only and do
  not demonstrate generalization; the source-held-out subject imbalance makes
  the validation/test metrics especially limited.

## Files and commands

- Dataset builder: `backend/training/prepare_verified_dataset.py`
- Baseline runner now accepts `--split-dir`:
  `backend/training/run_qa_baseline.py`
- Run dataset preparation:
  `/home/codespace/.python/current/bin/python -m backend.training.prepare_verified_dataset`
- Run the same one-epoch baseline:
  `/home/codespace/.python/current/bin/python -m backend.training.run_qa_baseline --epochs 1 --batch-size 8 --block-size 128 --learning-rate 0.0003 --seed 20261206 --split-dir backend/data/training/verified_qa_splits`

No frontend builds, API tests, or full-project audit were run.
