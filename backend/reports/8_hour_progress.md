# PrepZio 8-Hour Demo Progress

## Current phase: role data and retrieval interview flow

**Status: implemented and API-tested; custom model training remains deferred.**

### Completed

- Verified audit-approved sources and prepared isolated role JSONL datasets:
  - Python Developer: 43 total (12 Python, 2 OOPS, 29 Python DSA).
  - Java Developer: 901 total (899 Java source records with OOPS/DBMS topic
    mapping, plus 2 Java-language DSA records).
  - Full Stack Developer: 68 total (56 backend, 12 DBMS) from approved Java
    source records relevant to those topics.
- Preserved source ID, URL, file, license, attribution, audit status, and
  original subject on role records.
- Indexed all 847 Full-Stack corpus references separately without copying
  corpus text. 779 are from an explicitly all-rights-reserved Apress book;
  68 are from a source with no verified license. None are used for retrieval,
  and no candidate questions were derived from them.
- Added frontend-compatible start, answer, and early-end API routes under
  `/api/v1/interview/`.
- Implemented keyword retrieval from approved role Q&A and a clearly disclosed
  keyword-overlap feedback score; this path does not depend on a model
  checkpoint.
- Added API tests. All 4 pass with the active Python environment.

### Current constraints

- Python role coverage is Python, two OOPS Q&A, and DSA; approved Python DBMS
  Q&A is not available.
- Full Stack role coverage is currently only backend and DBMS. Approved
  HTML/CSS/JavaScript/React Q&A are not available.
- Answer scores are indicative lexical overlap, not semantic grading or
  execution-based correctness checks.
- Interview sessions are held in process memory and reset on API restart.
- The prepared JSONL files are retrieval inputs, not custom-model training
  data. No training was started.

### Exact next step

Run the backend API tests, then start the backend and frontend and exercise the
three supported role selections. Use the Full Stack coverage notice to
demonstrate the available backend/DBMS questions honestly. Before expanding
Full Stack coverage, license-audit candidate HTML/CSS/JavaScript/React sources
and obtain permission for any unlicensed or all-rights-reserved material.

### Commands

From the repository root:

```bash
/home/codespace/.python/current/bin/python -m unittest discover -s backend/tests -v
/home/codespace/.python/current/bin/python -m uvicorn backend.app:app --reload
```

In another terminal:

```bash
cd frontend
npm run dev
```

To deterministically rebuild the prepared role data from the audited source
files:

```bash
/home/codespace/.python/current/bin/python backend/training/prepare_role_datasets.py
```
