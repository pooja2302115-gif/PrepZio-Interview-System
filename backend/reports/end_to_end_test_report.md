# PrepZio End-to-End Test Report

Date: 2026-12-06

## Inputs reviewed

- `backend/reports/8_hour_progress.md`
- `backend/reports/8_hour_data_audit.md`
- `backend/data/training/role_dataset_manifest.json`

The documented commands are:

```bash
# Repository root
/home/codespace/.python/current/bin/python -m unittest discover -s backend/tests -v
/home/codespace/.python/current/bin/python -m uvicorn backend.app:app --reload

# Separate terminal
cd frontend
npm run dev
```

## Backend tests

Ran the documented `unittest` discovery command.

| Total | Passed | Failed | Errors |
|---:|---:|---:|---:|
| 4 | 4 | 0 | 0 |

Result: `Ran 4 tests ... OK`. No test failures or exceptions occurred.

`backend/model/test_model.py` is a standalone script guarded by `if __name__ ==
"__main__"` and contains no unittest test cases. It was not part of the
documented backend suite and was not run; no model training was started.

## Frontend build and live application

`cd frontend && npm run build` succeeded (Vite 8.3.8; 2,191 modules
transformed). Lightning CSS emitted non-fatal “Unknown at rule” warnings for
existing `@theme` and `@tailwind` directives. The build completed successfully.

The first build and Vite launch attempts were made from the repository root and
failed with `ENOENT` because the root has no `package.json`. Rerunning from
`frontend/` fixed the invocation; no package or environment changes were made.

Both dev servers were started with the documented commands and responded:

- FastAPI: `http://127.0.0.1:8000/health` returned HTTP 200.
- React/Vite: `http://localhost:5173/` returned HTTP 200.
- Browser-facing proxy: `http://localhost:5173/api/v1/status` returned HTTP
  200 and reported `checkpoint_missing` as expected.
- Vite proxy target is `http://127.0.0.1:8000`; the frontend has no
  `VITE_API_URL` override and uses its `/api/v1` fallback.

No Supabase secret values were read or printed, and environment variables were
not overwritten.

## Live interview workflow

Each workflow was exercised over HTTP through the Vite `/api/v1` proxy using
the frontend's multipart start and JSON answer contracts. The supplied answer
was intentionally generic, so the transparent keyword-overlap evaluator
returned 0/10 in these smoke runs. Feedback, score, next-question selection,
and early-end summary were all present.

| Role | Start/question | Answer feedback and score | Next question | End/summary | Coverage disclosed |
|---|---|---|---|---|---|
| Python Developer | HTTP 200; returned a DSA question | HTTP 200; feedback and 0/10 score | Yes | HTTP 200; summary returned | Yes; available subjects and missing Python DBMS Q&A |
| Java Developer | HTTP 200; returned a Java question | HTTP 200; feedback and 0/10 score | Yes | HTTP 200; summary returned | Yes; available subjects and notice that other unsupported subjects are excluded |
| Full Stack Developer | HTTP 200; returned a Backend question | HTTP 200; feedback and 0/10 score | Yes | HTTP 200; summary returned | Yes; explicitly lists missing HTML, CSS, JavaScript, and React; unverified chunks excluded |

The prepared role datasets contain Python 43, Java 901, and Full Stack 68
approved records. The 847 Full-Stack corpus chunks remain metadata-indexed
only; none are used for retrieval or question generation.

## Frontend/backend contract and CORS

For technical interviews, the frontend and backend request/response formats
match:

- `POST /api/v1/interview/start`: multipart `mode`, `job_role`, `resume`, and
  optional `company_name`; frontend-required `session_id` and `question` are
  returned.
- `POST /api/v1/interview/answer`: JSON `{session_id, answer_text}`; returns
  `feedback`, `score`, and `next_question`, or completion fields and summary.
- `POST /api/v1/interview/end`: JSON `{session_id}`; returns the interview
  summary.

The CORS preflight from `http://localhost:5173` to FastAPI returned HTTP 200
with `Access-Control-Allow-Origin: http://localhost:5173`. A preflight using
`http://127.0.0.1:5173` returned HTTP 400 because that origin is not in the
configured allowlist. The documented Vite URL uses `localhost`, and its
same-origin proxy works; direct cross-origin callers should use an allowed
origin or update deployment configuration.

One existing mode mismatch remains: the frontend also sends `mode=general`,
but the retrieval API supports `technical` only. A live general-mode request
returned HTTP 422 with an explicit “technical interviews only” message. The
general interview UI is therefore not compatible with this retrieval flow.

## Remaining limitations

1. Scores are lexical overlap feedback, not semantic grading or model
   evaluation; example code was not executed.
2. Full Stack approved Q&A covers Backend and DBMS only. HTML/CSS/JavaScript/
   React sources need license review and approval before use.
3. Python has no approved DBMS Q&A. Full-Stack text chunks remain excluded
   because 779 are explicitly all-rights-reserved and 68 are
   `LICENSE_UNVERIFIED`.
4. Session state is in process memory and is lost on API restart.
5. General interview mode is explicitly unsupported.
6. No custom model training or inference was performed; the status endpoint
   reports that the checkpoint is missing.

No datasets, source files, or checkpoints were modified.
