# PrepZio Dataset Storage

Raw input files live in `raw/`; processing never modifies them. The current
normalizer reads CSV, Parquet, JSON, and JSONL files, keeps source metadata and
existing IDs, and writes normalized per-subject JSONL to `processed/<subject>/`.
Files in other formats are reported as unsupported rather than converted into
invented question/answer records. PDFs are handled separately as source-page
text chunks, not mislabeled as question/answer pairs. The two full-stack books
with known rights restrictions in the existing source notes are explicitly
excluded and listed in the PDF-processing manifest.

From the repository root, process the supported raw records, extract PDF text
chunks into the existing corpus JSONL shape, and prepare training splits with:

```bash
python backend/training/prepare_subject_datasets.py
python backend/training/prepare_pdf_corpora.py
python backend/training/prepare_training_data.py
```

The processing and split counts are written to
`processed/subject_processing_manifest.json` and
`processed/training_data_manifest.json`. Exact question/answer pairs are kept
within one split; train, validation, and test JSONL/text files are written to
`processed/training_splits/`.

Instruction-format examples are stored under `instruction/prepared/`. They
are explicitly marked weakly derived: evaluation, score, feedback, and
missing-point targets use reference-identical answers only; follow-up targets
reuse another source question. There are no human-labeled incorrect/partial
answers or calibrated scores, so these examples do not establish reliable
semantic evaluation.
