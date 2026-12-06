# PrepZio Dataset Reconciliation

Audit date: 2026-12-06

No model training was started. No original top-level raw JSONL, nested batch,
PDF, or existing approval file was changed.

## Approval-count reconciliation

The per-record audit JSONL files are the authoritative status evidence. The
older subject final reports incorrectly counted total/deduplicated records as
approved and do not match those audit files:

| Subject | Raw records | Audit approved | Audit needs review | Audit rejected | Old final-report approved | Explanation |
|---|---:|---:|---:|---:|---:|---|
| Python | 14 | 14 | 27 | 0 | 41 | 41 is the entire 14+27 audit pool; the final report's extra rejected=1 has no matching row in `python_rejected.jsonl`. |
| Java | 565 | 899 | 28 | 13 | 940 | 940 is the entire 899+28+13 audit pool, not the approved count. |
| DSA | 34 | 34 | 2 | 0 | 36 | 36 is the entire 34+2 audit pool, not the approved count. |

All three old final reports say `NOT SATISFIED`. The corrected audit totals
across audited subjects are **956 approved, 79 needs review, 13 rejected**.
The 220 Python batches are separate and do not match any Python audit IDs.

## Exact raw and audit-pool counts for all 23 subjects

`Raw` is the record count in each top-level `backend/data/raw/<subject>.jsonl`.
Audit-pool columns count rows in the local per-record audit evidence; they
include approved rows absent from top-level raw files.

| Subject | Raw | Raw approved | Audit approved | Audit needs review | Audit rejected |
|---|---:|---:|---:|---:|---:|
| AI | 0 | 0 | 0 | 0 | 0 |
| Blockchain | 0 | 0 | 0 | 0 | 0 |
| C | 1 | 1 | 6 | 21 | 0 |
| Cloud | 0 | 0 | 0 | 0 | 0 |
| C++ | 3 | 3 | 3 | 1 | 0 |
| CSS | 0 | 0 | 0 | 0 | 0 |
| Data Analytics | 0 | 0 | 0 | 0 | 0 |
| Data Engineering | 0 | 0 | 0 | 0 | 0 |
| DBMS | 0 | 0 | 0 | 0 | 0 |
| DSA | 34 | 34 | 34 | 2 | 0 |
| Frameworks | 0 | 0 | 0 | 0 | 0 |
| Full-Stack | 0 | 0 | 0 | 0 | 0 |
| Git | 0 | 0 | 0 | 0 | 0 |
| HTML | 0 | 0 | 0 | 0 | 0 |
| Java | 565 | 565 | 899 | 28 | 13 |
| JavaScript | 0 | 0 | 0 | 0 | 0 |
| ML | 0 | 0 | 0 | 0 | 0 |
| Networking | 0 | 0 | 0 | 0 | 0 |
| OOPS | 0 | 0 | 0 | 0 | 0 |
| Operating System | 0 | 0 | 0 | 0 | 0 |
| Python | 14 | 14 | 14 | 27 | 0 |
| React | 0 | 0 | 0 | 0 | 0 |
| Software Engineering | 0 | 0 | 0 | 0 | 0 |
| **Total** | **617** | **617** | **956** | **79** | **13** |

The 23 top-level files contain five non-empty subject datasets and 18 empty
files. Of the 339 approved audit records absent from top-level raw files, 334
are Java and five are C. The five additional C records were not re-audited for
consolidation in this task and are not included in the current training splits.

## Python nested batches

All 220 records in `backend/data/raw/subjects/batches/` are separately
classified `NEEDS_REVIEW`; none is approved for training. 190 rows say
`PrepZio Original`, 30 have no source label, and all 220 lack repository,
source-file, URL, license, attribution, and an existing audit match. Exact
question comparison against the local CodePrep and PyShine source trees found
no source match. Two near-duplicate pairs were identified. The detailed
findings and per-record decisions are in:

- `backend/reports/python_provenance_audit.md`
- `backend/data/audit/python_batch_review.jsonl`

## Additional Java records

The 334 approved audit rows not present in the 565-row raw Java file are
traceable to:

- Repository: [ashudhanda/java-interview-questions](https://github.com/ashudhanda/java-interview-questions)
- Local checked-out source commit: `4d657b2bcbcefb3eedf78056e4841c5f40eabbd4`
- License: MIT, copyright Ashu Dhanda (2026), at
  [LICENSE at the checked-out commit](https://github.com/ashudhanda/java-interview-questions/blob/4d657b2bcbcefb3eedf78056e4841c5f40eabbd4/LICENSE)
- Required attribution: `MIT License, Copyright (c) 2026 Ashu Dhanda`

For all 334: the audit and validation fields say `APPROVED`; subject, source
URL, license, attribution, and source-file fields are present; all 68 cited
source files exist; and the normalized questions and answers match their
cited files. No exact or high-overlap (`Jaccard >= 0.90`) question duplicates
were found against the existing 565 raw Java records or within the 334
additions. Their prior technical validation is source-backed text review; no
code execution is claimed. 232 have fenced Java-labelled code examples; none
were compiled in this audit. The row-level evidence does not establish rights
for any undisclosed third-party material in the repository; that remains a
manual rights-check caveat.

Two records are held from standalone Q&A consolidation without changing their
existing audit approvals:

| ID | Consolidation status | Reason |
|---|---|---|
| `java_0f048870f8a4` | `NEEDS_REVIEW` | The question is only “Predict the output”; the program is inside the answer. |
| `java_ff3ee659270c` | `NEEDS_REVIEW` | The question is a “Common Beginner Mistakes” section heading, not an interview question. |

The separate decision record is
`backend/data/audit/java_additional_consolidation_review.jsonl`. The remaining
**332** are eligible for a separate, provenance-preserving consolidated Java
view, with the MIT notice retained. This yields 897 Java Q&A candidates
(565 raw + 332 additions); the two held records remain excluded. This does not
overwrite `raw/java.jsonl` or the original audit statuses. Regenerate splits
before any future training.

The older Java duplicate validation says `NEEDS_REVIEW`; the 34 entries in
`duplicate_resolution.jsonl` are all marked non-exact and resolved as
“preserve both as alternative answers.” Twenty entries touch two of the
additional records; those two are independently held above for prompt quality,
not silently reclassified as duplicates.

## Training disposition

- **Safe currently in the audited top-level raw pool:** 617 records. Existing
  splits remain 491 train / 64 validation / 62 test.
- **Safe to add to a new consolidated pool:** the 332 Java IDs defined as
  approved Java audit rows absent from `raw/java.jsonl`, excluding the two IDs
  above; keep their repository URL, source file, MIT license, and attribution.
- **Not safe to use:** all 220 Python batch records; 27 Python, 28 Java, and
  two DSA records marked `NEEDS_REVIEW`; 13 Java records marked `REJECTED`;
  the two Java consolidation holds; unverified/prohibited corpus chunks.
- **Not assessed for addition here:** five approved C audit rows absent from
  `raw/c.jsonl`.

No training or split regeneration was run. The updated per-subject counts and
these separate reconciliation decisions are recorded in
`backend/data/manifests/dataset_manifest.json` and
`backend/data/manifests/dataset_checklist.md`.
