# Python Batch Provenance Audit

Audit date: 2026-12-06

## Decision

All **220** records in `backend/data/raw/subjects/batches/` are classified
`NEEDS_REVIEW`. None is approved for training. This does not change any
existing audit decision; these batch IDs do not occur in the existing Python
approved, needs-review, or rejected audit files.

The per-record decisions are in
`backend/data/audit/python_batch_review.jsonl`. The original batch files have
not been modified.

## Batch inventory and source evidence

| Batch file | Records | Stored source label |
|---|---:|---|
| `python_001.jsonl` | 30 | `PrepZio Original` |
| `python_002.jsonl` | 30 | `PrepZio Original` |
| `python_003.jsonl` | 30 | `PrepZio Original` |
| `python_004.jsonl` | 30 | 30 records have no source field |
| `python_005.jsonl` | 100 | `PrepZio Original` |
| **Total** | **220** | **190 labeled; 30 missing** |

IDs are `python_000001` through `python_000220`. The batch rows do not contain
an original repository, source file, source URL, license, attribution, or
`source_id`. The label `PrepZio Original` is an unsubstantiated source claim,
not evidence of authorship or reuse rights.

I checked the two Python Q&A repositories present in the local source tree:

- [CodePrep Open Interview Questions](https://github.com/codeprepdev/codeprep-questions),
  local commit `1bc3a641cabdcef8bec6771bded34761911a60f5`. Its `LICENSE` and
  README identify CC BY 4.0 and require attribution to CodePrep/codeprep.dev.
  The README permits commercial use, adaptation, redistribution and training
  with attribution.
- [PyShine Python Interview Questions](https://github.com/pyshine-labs/python-interview-questions),
  local commit `c4ae3a3c5dc12e5a8eec4cbafd3f015ba6dcac8d`. Its README and
  `LICENSE` identify CC0 1.0.

Neither repository can be assigned as the batch origin: a normalized exact
question-text search found **zero matches** in the checked local source files.
No evidence links any batch record to either license. These repositories are
comparison candidates only; their licenses do not authorize reuse of the
unattributed batches. This was a check of the available local candidate
repositories, not an exhaustive search of every public source; the original
source remains unresolved for every batch record.

## Record checks

- 220/220 have non-empty `id`, `subject`, `topic`, `question`, `answer`,
  `difficulty`, and `question_type`.
- 220/220 carry the subject label `Python`; no off-subject label was found.
- Question lengths are at least 30 characters; answer lengths are at least
  198 characters.
- No exact duplicate question or answer was found within the batches or
  against the current Python raw, approved, and needs-review records.
- Two high-overlap question pairs require deduplication review:
  - `python_000026` / `python_000192` — same module-versus-package question,
    phrased in reverse order.
  - `python_000042` / `python_000132` — `sorted` versus `list.sort`.
- The records are structurally complete and generally Python-labelled, but
  correctness, completeness of technical nuance, and originality were not
  independently verified for all 220. No answer is represented as technically
  approved.

## Classification

| Decision | Count | Basis |
|---|---:|---|
| `APPROVED` | 0 | No record has traceable origin, license/permission, attribution, or matching approval evidence. |
| `NEEDS_REVIEW` | 220 | Source and rights are unverified; technical accuracy has not been independently reviewed. |
| `REJECTED` | 0 | No record was rejected on a verified content or subject defect in this audit. |

**Disposition:** exclude all 220 from the approved/consolidated training pool.
To reconsider them, obtain verifiable author/source records and license
evidence, resolve the two near-duplicate pairs, then complete technical review.
If source provenance cannot be established, leave them excluded.
