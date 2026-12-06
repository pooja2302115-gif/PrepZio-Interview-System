# PrepZio Interview Instruction Data

Run `python backend/training/prepare_training_data.py` after processing raw
datasets to create `prepared/train.jsonl`, `prepared/validation.jsonl`, and
their `.txt` training views. Each example uses instruction/input/output fields
and retains its source record ID and source metadata.

The examples are weakly derived from source Q&A, not human instruction labels.
Evaluation-related examples use a candidate answer identical to the reference
and therefore only supply positive examples; follow-up examples select an
existing question from the same subject/topic. See `prepared/manifest.json`
for counts and limitations. Partial/wrong candidate answers, human feedback,
and calibrated scoring labels are not present in the raw datasets.
