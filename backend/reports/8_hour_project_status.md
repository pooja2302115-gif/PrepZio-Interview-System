# PrepZio 8-Hour Project Status

Report date: 2026-12-06

## Scope

This is a read-only inspection of the repository. No datasets, PDFs, checkpoints, source files or original corpus files were modified or deleted.

## Repository structure

The repository contains:

- `frontend/`: React/Vite application, already built and with a `dist/` build output.
- `backend/app.py`: FastAPI application entry point.
- `backend/model/`: custom PyTorch Transformer model, configuration and inference.
- `backend/tokenizer/`: Hugging Face BPE tokenizer implementation and training script.
- `backend/training/`: pretraining, fine-tuning, data-loader and master-dataset scripts.
- `backend/resume/`: PDF/DOCX/TXT parsing and role-based resume analysis.
- `backend/rag/`: resume indexing/retrieval implementation.
- `backend/data/`: raw, processed, instruction, audit, manifest and license data.
- `backend/reports/`: saved project reports.

## What is already working

- FastAPI imports successfully.
- The main FastAPI routes are registered:
  - `GET /`
  - `GET /health`
  - `GET /api/v1/status`
  - `POST /api/v1/chat`
  - `GET /api/v1/subjects`
  - `POST /api/v1/resume/upload`
  - `POST /api/v1/resume/ask`
  - `POST /api/v1/resume/analyze`
- CORS, Pydantic request models and OpenAPI routes are configured.
- Resume text extraction and role-based keyword analysis are implemented.
- Resume upload, chunking and retrieval code is implemented in the backend.
- A real tokenizer exists at `backend/data/processed/tokenizer.json`.
- Tokenizer verification succeeded with `8000` vocabulary entries and special IDs 0-6.
- Pretraining and fine-tuning modules can import through `python -m backend.training...`.
- Pretraining data files exist.
- Supabase variables are configured in the frontend, and Supabase auth/profile/practice-score code is present.
- The frontend is installed and a production `dist/` directory exists.
- Java has substantial existing processed and instruction data:
  - processed/deduplicated: 940 records
  - instruction approved: 940 records
  - audit approved: 899, needs review: 28, rejected: 13

## Model architecture

The model is a custom decoder-only Transformer implemented in `backend/model/`:

- Default configuration:
  - vocabulary: 8000
  - maximum sequence length: 512
  - `d_model`: 256
  - attention heads: 8
  - Transformer layers: 6
  - feed-forward width: 1024
  - dropout: 0.1
- The model uses token/position embeddings, Transformer blocks, final LayerNorm and a tied input/output embedding head.
- `backend/model/inference.py` loads `checkpoints/best_model.pt`, verifies model configuration and tokenizer vocabulary, then performs top-k sampling.

No checkpoint file exists under `checkpoints/`, so the model cannot currently load or generate.

## Checkpoint and generation status

Verified with the configured system Python:

- tokenizer loads successfully;
- `checkpoints/best_model.pt` is missing;
- model loading returns `FileNotFoundError`;
- no sample response can be generated.

The Pylance `.venv` was also observed to lack `torch` and `tokenizers`; use the configured system environment or the repository environment that has the dependencies. No packages were installed during this inspection.

## Training pipeline status

Pretraining:

- `backend/data/processed/pretraining_train.txt`: exists, 71,989 bytes, 1,043 lines.
- `backend/data/processed/pretraining_validation.txt`: exists, 7,692 bytes, 113 lines.
- `backend/data/processed/tokenizer_corpus.txt`: exists, 7,914,640 bytes.
- `backend/tokenizer/tokenizer.json` or [backend/data/processed/tokenizer.json] exists and loads.
- `python -m backend.training.pretrain --help` succeeds.
- Direct `python backend/training/pretrain.py --help` fails because the package module path is not on `sys.path`; the supported module form is `python -m backend.training.pretrain`.
- Pretraining can likely run once the current environment uses the installed dependencies, but it has not been started or evaluated.

Instruction fine-tuning:

- `python -m backend.training.finetune --help` succeeds.
- `backend/data/instruction/train.txt` is missing.
- `backend/data/instruction/validation.txt` is missing.
- no pretrained checkpoint exists.
- Fine-tuning cannot run until pretraining produces a checkpoint and instruction train/validation files are prepared.

The direct pretraining script command should be invoked as a module for package-relative imports, or the script should be invoked from a context that adds the repository root to `PYTHONPATH`.

## Verified dataset counts

### Python

- Processed subject extraction: 42
- Processed deduplicated: 42
- Processed classified: 41
- Instruction approved: 41
- Instruction rejected: 1
- Audit approved: 14
- Audit needs review: 27
- Audit rejected: 0
- Master subject corpus: 203 text chunks
- Final report: 41 approved primary, 1 rejected, 0 needs review, status not satisfied

The 41 instruction approved records and 14 audit-approved records are different views; the audit summary is the more conservative record-level status.

### Java

- Processed extracted: 974
- Processed deduplicated: 940
- Processed classified: 940
- Instruction approved: 940
- Instruction rejected: 0
- Audit approved: 899
- Audit needs review: 28
- Audit rejected: 13
- Master subject corpus: 2,553 text chunks
- Final report: 940 approved, 0 rejected, 0 needs review as reported by that pipeline, but the detailed audit differs

### Full-Stack

- Processed pipeline files: all 0 records
- Instruction approved: 0
- Instruction rejected: 0
- Master subject corpus: 847 text chunks
- No structured approved Full-Stack Q&A dataset is currently available.

### C

- Processed C extracted batch: 27
- Approved: 27
- Needs review: 0
- Rejected: 0
- Master corpus: 464 PDF text chunks
- Target work is incomplete and C source data is outside the three primary 8-hour roles.

### C++

- Processed C++ extracted batch: 4
- Approved: 3
- Needs review: 1
- Rejected: 0
- Master corpus: 41 PDF text chunks
- C++ source and technical work remains incomplete.

### DSA

- Processed classified/deduplicated/validated: 36
- Instruction approved: 36
- Audit approved: 34, needs review: 2
- This is supporting technical-interview content, not one of the three primary role datasets.

## Existing master dataset

`backend/training/build_master_dataset.py` targets 21,000 records across 13 subjects, but no master file verification found a complete 21,000 target. `backend/data/raw/subjects/batches/python_001.jsonl` through `python_005.jsonl` exist, but the Python target should not be inferred from batch presence.

## Frontend API configuration

- Frontend default API base: `VITE_API_URL`, otherwise `/api/v1`.
- Chat frontend calls `POST /chat`.
- Resume checker calls `POST /resume/analyze`.
- Technical and general interview frontend calls:
  - `POST /interview/start`
  - `POST /interview/answer`

## Missing or mismatched frontend integration

1. `POST /api/v1/interview/start` is not implemented.
2. `POST /api/v1/interview/answer` is not implemented.
3. Chat frontend sends `session_id`, but `ChatRequest` declares `conversation_id`.
4. Chat frontend expects `session_id` in the response, while FastAPI returns `conversation_id`.
5. Resume chat frontend expects a `profile` object, but the backend analyze response is `{success, analysis}`.
6. `resume.jsx` expects `result.analysis` and `analysis.skillsFound`, while backend `analyze_resume_text()` returns the repository's internal analysis shape. The frontend and backend resume response schemas need an explicit adapter or one shared contract.
7. The chat frontend calls `/resume/analyze` with no `target_role` or `job_description`; the FastAPI endpoint requires `target_role` as form data.
8. Resume upload endpoints exist, but interview session state and answer evaluation are absent.

## Supabase status

- Frontend Supabase URL and anonymous key are configured through `frontend/.env.local`.
- Backend Supabase URL and key variables are configured through `.env`.
- The frontend uses Supabase for:
  - authentication;
  - `profiles`;
  - `practice_activity`;
  - `practice_scores`.
- No Supabase schema/migration files or table creation SQL were found.
- Backend code is not using Supabase for the chat or interview endpoints.
- Supabase table existence and authentication backend behavior were not remotely verified.
- The secret key must not be committed or exposed to frontend code; the frontend should continue to use only the publishable/anonymous key.

## Critical blockers

1. No checkpoint exists, so `/api/v1/chat` cannot generate.
2. Instruction fine-tuning cannot run: train/validation files and a pretrained checkpoint are missing.
3. Full-Stack approved data is 0.
4. Python conservative approved audit data is only 14; the instruction folder has 41 approved.
5. Java has 899 conservatively audited approved records, enough to use in a demo but below a fully complete 1,200 target.
6. Interview start/evaluation endpoints are missing.
7. Chat request/response fields do not match frontend expectations.
8. Resume response schemas are inconsistent across frontend components and FastAPI.
9. Direct training-script invocation fails package import unless run as a module.
10. The Pylance `.venv` lacks runtime dependencies even though the system interpreter has them.
11. No Supabase migration/table verification is present.

## Shortest execution sequence for a demonstrable three-role system

1. **Freeze one response contract**
   - Align chat with `session_id` or `conversation_id`, not both.
   - Implement or map `/api/v1/interview/start` and `/api/v1/interview/answer`.
   - Normalize resume analysis JSON for both resume frontend screens.

2. **Build the fastest usable data set**
   - Use Java instruction approved records as the first demonstrable role data.
   - Use Python instruction approved records plus a clearly visible demo/candidate boundary for Python.
   - Build a small Full-Stack interview subset from existing approved HTML/CSS/JavaScript/React/DBMS/DSA data only after licensing/status review.
   - Do not train on unapproved or needs-review records.

3. **Prepare instruction files**
   - Build `backend/data/instruction/train.txt` and `validation.txt` from approved role-specific records.
   - Preserve subject and difficulty metadata for prompt construction.

4. **Run pretraining**
   - Use `python -m backend.training.pretrain --epochs 1` initially for a demonstrable checkpoint.
   - Prefer CPU-compatible low batch/block size until performance is verified.

5. **Run fine-tuning**
   - Fine-tune from `checkpoints/best_model.pt`.
   - Save and verify `checkpoints/latest_model.pt` and `checkpoints/best_model.pt`.

6. **Verify inference**
   - Load the tokenizer and checkpoint together.
   - Generate one sample for each of Python, Java and Full-Stack.
   - Verify that the API `/health`, `/status` and `/chat` paths work.

7. **Wire frontend**
   - Implement the two missing interview endpoints or replace them with one working local question bank.
   - Patch chat/session field mismatch.
   - Patch resume response mismatch.

8. **Run a short end-to-end smoke test**
   - login;
   - resume upload/analyze;
   - chat;
   - technical interview start and answer;
   - general interview flow if required.

## Recommended exact next action

Prepare a small approved instruction dataset for the three roles, starting with Python and Java existing approved records plus Full-Stack subject subsets, then run the tokenizer/pretraining smoke path and correct the chat/interview API contracts. Do not begin a full 21,000-record build or fine-tune before the missing API contracts and checkpoint are resolved.
