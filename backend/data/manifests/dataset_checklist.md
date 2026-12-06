# PrepZio Dataset Inventory and Checklist

- Raw subject JSONL files: 23
- Raw records: 617
- All JSONL records under `raw/` including nested batches: 837
- Raw records matched to approval evidence: 617
- Nested raw batch records not approved for use: 220
- Nested Python batch decisions: {'NEEDS_REVIEW': 220}
- Additional Java approved records outside raw: 334 ({'APPROVED_FOR_CONSOLIDATION': 332, 'NEEDS_REVIEW': 2})
- Archived JSONL records excluded from active datasets: 471
- Approved records in audit pools but absent from raw files: 339
- Empty raw subject files are inventoried as zero records, not as completed datasets.
- License findings reflect the local audit files; they are not a fresh remote license re-check.

| Subject | Raw | Beginner | Intermediate | Advanced | Approved raw | Review raw | Rejected raw | Approved audit pool | Review pool | Rejected pool | License | Processing |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| ai | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | NOT_AUDITED | NO_RAW_RECORDS |
| blockchain | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | NOT_AUDITED | NO_RAW_RECORDS |
| c | 1 | 1 | 0 | 0 | 1 | 0 | 0 | 6 | 21 | 0 | MIXED | APPROVED_RAW_RECORDS_SPLIT_PARTIAL_COVERAGE |
| cloud | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | NOT_AUDITED | NO_RAW_RECORDS |
| cpp | 3 | 0 | 1 | 2 | 3 | 0 | 0 | 3 | 1 | 0 | MIXED | APPROVED_RAW_RECORDS_SPLIT |
| css | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | NOT_AUDITED | NO_RAW_RECORDS |
| data_analytics | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | NOT_AUDITED | NO_RAW_RECORDS |
| data_engineering | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | NOT_AUDITED | NO_RAW_RECORDS |
| dbms | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | NOT_AUDITED | NO_RAW_RECORDS |
| dsa | 34 | 30 | 4 | 0 | 34 | 0 | 0 | 34 | 2 | 0 | APPROVED | APPROVED_RAW_RECORDS_SPLIT |
| frameworks | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | NOT_AUDITED | NO_RAW_RECORDS |
| fullstack | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | NOT_AUDITED | NO_RAW_RECORDS |
| git | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | NOT_AUDITED | NO_RAW_RECORDS |
| html | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | NOT_AUDITED | NO_RAW_RECORDS |
| java | 565 | 200 | 200 | 165 | 565 | 0 | 0 | 899 | 28 | 13 | APPROVED | APPROVED_RAW_RECORDS_SPLIT |
| javascript | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | NOT_AUDITED | NO_RAW_RECORDS |
| ml | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | NOT_AUDITED | NO_RAW_RECORDS |
| networking | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | NOT_AUDITED | NO_RAW_RECORDS |
| oops | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | NOT_AUDITED | NO_RAW_RECORDS |
| operating_system | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | NOT_AUDITED | NO_RAW_RECORDS |
| python | 14 | 9 | 4 | 1 | 14 | 0 | 0 | 14 | 27 | 0 | APPROVED | APPROVED_RAW_RECORDS_SPLIT |
| react | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | NOT_AUDITED | NO_RAW_RECORDS |
| software_engineering | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | NOT_AUDITED | NO_RAW_RECORDS |

## Nested Python batches and report discrepancies

The separate `subjects/batches` folder contains 220 candidate records in 5 files. Only 0 have a source URL, 0 have a license field, and 0 have an audit status. None match the Python audit IDs, so these batches are not counted as approved or included in training splits. Per-record decisions are in `backend/data/audit/python_batch_review.jsonl`.

## Java records approved outside the top-level raw file

334 additional Java records match approved audit rows. 334 question texts and 334 answers match their cited source files; 0 exact question duplicates were found against top-level Java raw data. Near-duplicate pairs at Jaccard >= 0.90: 0 against raw and 0 within additions. Consolidation review: {'APPROVED_FOR_CONSOLIDATION': 332, 'NEEDS_REVIEW': 2}. Existing `APPROVED` audit decisions are preserved.

| Subject | Final report status | Reported extracted/deduplicated | Legacy report claimed approved/review/rejected | Audit approved/review/rejected | Technical accuracy | Duplicate audit |
|---|---|---:|---:|---:|---|---|
| dsa | NOT SATISFIED | 36/36 | 36/0/0 | 34/2/0 | NOT_FULLY_AUTOMATED | PASS |
| java | NOT SATISFIED | 974/940 | 940/0/0 | 899/28/13 | NOT_FULLY_AUTOMATED | NEEDS_REVIEW |
| python | NOT SATISFIED | 42/42 | 41/0/1 | 14/27/0 | NOT_FULLY_AUTOMATED | PASS |

Final-report approval totals that differ from the explicit audit pools are not used to authorize records. Technical accuracy is not fully automated in these validation reports.

## Archived datasets (not active Q&A)

- `backend/data/archive/old_dsa/prepzio_dsa_corpus.jsonl`: 471 archived_text_chunks_not_QA; source URL/license/audit fields present: False/False/False; excluded from training.

## Important reconciliation

Raw-record approval counts are established by matching raw IDs to audit and validation evidence; raw rows do not carry an `audit_status` field. Audit-pool counts include records in the existing audit files whether or not they are present in the top-level raw subject JSONL. The `approved_audit_records_not_in_raw` field makes this difference explicit.

## Training splits

Current approved raw split counts: {'train': 491, 'validation': 64, 'test': 62}. The existing split manifest is preserved and remains scoped to the 617 approved raw records.

## Processed text-corpus artifacts (not interview Q&A)

| Artifact | Chunks | Source license status | Training eligible | Retrieval eligible |
|---|---:|---|---|---|
| `backend/data/processed/books/dsa/an_open_guide_dsa.jsonl` | 88 | NEEDS_MANUAL_REVIEW | No | No |
| `backend/data/processed/books/dsa/an_open_guide_dsa_clean.jsonl` | 86 | NEEDS_MANUAL_REVIEW | No | No |
| `backend/data/processed/subjects/prepzio_aiml_corpus.jsonl` | 582 | LICENSE_UNVERIFIED | No | No |
| `backend/data/processed/subjects/prepzio_blockchain_corpus.jsonl` | 94 | LICENSE_UNVERIFIED | No | No |
| `backend/data/processed/subjects/prepzio_c_corpus.jsonl` | 464 | PROHIBITED | No | No |
| `backend/data/processed/subjects/prepzio_cpp_corpus.jsonl` | 41 | LICENSE_UNVERIFIED | No | No |
| `backend/data/processed/subjects/prepzio_dbms_corpus.jsonl` | 375 | LICENSE_UNVERIFIED | No | No |
| `backend/data/processed/subjects/prepzio_fullstack_corpus.jsonl` | 847 | MIXED_PROHIBITED_AND_UNVERIFIED | No | No |
| `backend/data/processed/subjects/prepzio_java_corpus.jsonl` | 2553 | LICENSE_UNVERIFIED | No | No |
| `backend/data/processed/subjects/prepzio_oop_corpus.jsonl` | 54 | LICENSE_UNVERIFIED | No | No |
| `backend/data/processed/subjects/prepzio_oscn_corpus.jsonl` | 41 | LICENSE_UNVERIFIED | No | No |
| `backend/data/processed/subjects/prepzio_python_corpus.jsonl` | 203 | LICENSE_UNVERIFIED | No | No |
| `backend/data/processed/subjects/prepzio_se_corpus.jsonl` | 1334 | LICENSE_UNVERIFIED | No | No |

These chunks remain preserved but excluded from training and retrieval. The CC BY DSA book extraction includes an 'except where otherwise noted' clause and has not received a file-level third-party content audit.

## Role retrieval datasets

- `python_developer`: 43 records; subjects `{'DSA': 29, 'OOPS': 2, 'Python': 12}`.
- `java_developer`: 901 records; subjects `{'DBMS': 21, 'DSA': 2, 'Java': 863, 'OOPS': 15}`.
- `full_stack_developer`: 68 records; subjects `{'Backend': 56, 'DBMS': 12}`.
