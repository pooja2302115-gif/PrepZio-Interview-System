# PrepZio Role Demo Data Audit

## Scope and method

This phase uses only rows marked `APPROVED` in the existing audited JSONL
sources and requires both `audit_status` and `validation_status` to be
`APPROVED`, with source URL, license, and attribution present. Existing source
and corpus files were read but not modified. No model training was run.

The role datasets preserve each source row and add `role`, `role_subject`, and
`source_subject` fields. Exact normalized question duplicates were checked
within each generated role dataset; none were found. No new near-duplicate or
independent technical re-review of every source answer was performed.

## Verified source counts and role availability

| Role | Prepared records | Role-subject counts | Difficulty counts |
|---|---:|---|---|
| Python Developer | 43 | Python 12; OOPS 2; DSA 29 | Beginner 38; Intermediate 4; Advanced 1 |
| Java Developer | 901 | Java 863; OOPS 15; DBMS 21; DSA 2 | Beginner 486; Intermediate 250; Advanced 165 |
| Full Stack Developer | 68 | Backend 56; DBMS 12 | Beginner 52; Intermediate 12; Advanced 4 |

These are role-prepared Q&A counts, not counts of newly collected questions.
The source-specific audited counts remain Python 14, Java 899, and DSA 34.
Python's 29 DSA additions come from the approved Python DSA source. Java's two
DSA additions are the approved records with Java code. The other three
cross-language DSA records were not added to either role.

Java's approved source records were grouped into OOPS (15) and DBMS (21: SQL
and JDBC topics) where their audited topic labels support that classification.
The Full Stack dataset uses only approved Java-source records whose topics are
REST/HTTP, Spring Boot, Hibernate/JPA, microservices, JDBC, or SQL. Their
original source subject and provenance remain in each record.

The included source/licence breakdown, from the existing approved source
audits, is:

| Included records | Source | License / attribution |
|---|---|---|
| Python 14 | [PyShine Python Interview Questions](https://github.com/pyshine-labs/python-interview-questions) | CC0-1.0; PyShine attribution is retained in each record |
| Python DSA 29 | [Complete DSA in Python](https://github.com/abdulaziz7225/complete-dsa-in-python) | MIT; contributor attribution is retained |
| Java 899 and Full Stack backend/DBMS 68 | [Java Made Easy](https://github.com/ashudhanda/java-interview-questions) | MIT; Copyright (c) 2026 Ashu Dhanda |
| Java DSA 2 | [InterQues](https://github.com/acmbvp/InterQues) | MIT; Copyright (c) 2020 |

These are the sources actually represented in the prepared role files. The
source audit records are saved in
`backend/data/manifests/python_license_audit.json`,
`backend/data/manifests/java_license_audit.json`, and
`backend/data/manifests/dsa_license_audit.json`. This phase relied on those
existing audits and did not re-audit upstream repository commits.

Python has two approved OOPS records (polymorphism and abstraction) and no
approved DBMS Q&A. The Full Stack role has no approved HTML, CSS, JavaScript,
or React Q&A. It currently has only the backend/DBMS coverage listed above.

## Full-Stack corpus and license gate

The existing Full-Stack corpus contains 847 text chunks, not structured or
approved Q&A:

- 779 chunks reference `The-Full-Stack-Developer.pdf`. Its copyright-page
  chunk identifies Chris Northwood and Apress, states copyright (2018), and
  explicitly reserves rights including electronic adaptation and information
  storage/retrieval. The page includes DOI
  `https://doi.org/10.1007/978-1-4842-4152-3`. This source is marked
  `PROHIBITED` for this reuse absent permission.
- 68 chunks reference `fullstack.pdf`. The source/license audit is empty, so
  these chunks are `LICENSE_UNVERIFIED`.

The separate index contains 847 provenance-only entries (source, page, chunk
ID, and status). It stores no corpus text, makes zero chunks retrieval-eligible,
and produces zero question candidates. The candidate JSONL is intentionally
empty; deriving questions from prohibited or unverified material is blocked
pending permission and license review.

## Retrieval/API implementation

The technical interview flow is integrated at the existing `/api/v1` prefix,
matching the frontend's Vite proxy and fetch contract:

- `POST /api/v1/interview/start` accepts multipart `mode`, `job_role`, `resume`,
  and optional `company_name`. It returns `session_id`, `question`,
  `first_question`, question details/provenance, a five-question limit, and a
  role-coverage notice.
- `POST /api/v1/interview/answer` accepts JSON `session_id` and `answer_text`.
  It returns per-answer feedback, a 0–10 indicative score, strengths, missing
  reference points, and the next question. After five answers it returns
  `is_complete` and UI-compatible summary fields (`overall_score`, `questions`,
  `strengths`, `weak_areas`, and `suggestions`).
- `POST /api/v1/interview/end` accepts JSON `session_id` and returns the
  summary for an early-ended session.

Question selection is lexical retrieval over role-filtered, approved Q&A.
Answer scoring is a transparent reference-keyword-overlap heuristic, not model
evaluation, semantic grading, or code execution. Session state is in memory
and is lost when the API process restarts. Full Stack responses disclose the
limited approved subject coverage.

## Validation and remaining work

`/home/codespace/.python/current/bin/python -m unittest discover -s backend/tests -v`
passed all 4 API tests. The tests cover starting and completing a five-question
session, the limited Full Stack coverage notice, Java source provenance, and
unsupported-role rejection.
The generated JSONL files were parsed and checked for actual row counts,
approval status, difficulty counts, provenance fields, and exact duplicates.

No frontend files were changed, no custom model/checkpoint was loaded, and no
training or code-example execution was claimed.

Remaining blockers:

1. Obtain or audit reusable, approved Full Stack sources for HTML, CSS,
   JavaScript, and React; obtain written permission for the Apress book before
   any content reuse.
2. Expand Python OOPS coverage and add approved Python DBMS Q&A if broader
   coverage for those topics is required.
3. Replace the heuristic answer score with human-reviewed or model-based
   evaluation only after suitable evaluation data and model availability.
4. Add persistent session storage if the demo must survive API restarts or run
   across multiple workers.

## Files created or updated

- `backend/data/training/python_developer.jsonl`
- `backend/data/training/java_developer.jsonl`
- `backend/data/training/full_stack_developer.jsonl`
- `backend/data/training/full_stack_knowledge_index.jsonl`
- `backend/data/training/full_stack_question_candidates.jsonl` (empty)
- `backend/data/training/role_dataset_manifest.json`
- `backend/training/prepare_role_datasets.py`
- `backend/interview_demo.py`
- `backend/tests/test_interview_demo.py`
- `backend/app.py` (interview router registration)
- `backend/reports/8_hour_data_audit.md`
- `backend/reports/8_hour_progress.md`
