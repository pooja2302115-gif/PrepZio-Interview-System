# PrepZio Final Integration and Training Status

Date: 2026-12-06

## Final application verification — 2026-12-06

This update supersedes earlier live Full-Stack results below: the current
user-facing retrieval pipeline uses the verified 949-record corpus, which has
no Full-Stack role records.

- `cd frontend && npm run build` passed after the interview setup changes
  (Vite 8.3.8; 2,191 modules). Lightning CSS printed non-fatal warnings for
  existing `@theme` and `@tailwind` rules. `npx eslint src/interview.jsx`
  passed.
- FastAPI and Vite were running at verification time. FastAPI health,
  `http://localhost:5173/`, and the Vite `/api/v1/status` proxy each returned
  HTTP 200.
- Technical Interview now offers only roles supported by the verified
  retrieval API. It exposes optional subject and difficulty filters and sends
  selected values in the multipart start request. General Interview retains
  its broader role options and does not send technical filters.
- Full Stack remains unavailable: the technical setup shows the missing
  approved subject coverage and blocks starting an interview. The backend also
  returns a coverage error rather than substituting unrelated or unverified
  records.
- Previously verified HTTP workflows for Python and Java technical interviews
  and General Interview completed through the Vite proxy, including feedback,
  scores, next question, and end summary. Chat retrieval for Python and Java
  also returned sourced answers. No browser-driven session was available in
  this verification, so login/dashboard, browser console, and UI network
  inspection are not claimed.
- Resume analysis returned results in prior API testing. A live resume upload
  did not complete within the 20-second smoke-test window while initializing
  its uncached sentence-transformer model; upload success is not claimed.
- Supabase login/dashboard remains unverified because runtime Supabase
  configuration is unavailable. No datasets or checkpoints were changed.

## Continuation update — 2026-12-06

This update supersedes earlier statements in this report where results differ.

- Inventory and approval reconciliation are saved in
  `../data/manifests/dataset_manifest.json` and
  `../data/manifests/dataset_checklist.md`.
- The 23 top-level raw subject JSONL files contain **617 actual records**:
  Beginner 240, Intermediate 209, Advanced 168. All 617 IDs match approval
  evidence. Raw status counts are Approved 617, Needs Review 0, Rejected 0.
- Existing retrieval role files contain Python Developer 43 records
  (Python 12, DSA 29, OOPS 2), Java Developer 901 (Java 863, DBMS 21,
  DSA 2, OOPS 15), and Full-Stack Developer 68 (Backend 56, DBMS 12).
  Full-Stack has no HTML/CSS/JavaScript/React records; Python has no DBMS
  records. These are retrieval datasets, not the 617-record training split.
- Recursive inspection finds 28 JSONL files and **837 records under `raw/`**:
  the 617 active top-level records plus 220 candidate Python batch records in
  `raw/subjects/batches/`. None of the 220 batch IDs match the Python audit
  pools; none has a source URL, license, or audit status (190 say
  `PrepZio Original`; 30 omit a source). They are not approved or used.
  `raw/` also contains 23 PDFs and repository/source files.
- Across the separate existing audit pools, counts are Approved 956,
  Needs Review 79, Rejected 13. These are not raw-file counts. **339 approved
  audit records are absent from top-level raw files** (Java 334, C 5); Java's
  approved source-audit records are represented in the existing Java role
  dataset, but are not in the existing 617-record training splits.
- Three older subject final reports conflict with the explicit audit JSONL:
  Python reports 41 approved vs 14 approved audit rows; Java reports 940 vs
  899; DSA reports 36 vs 34. All three final reports say `NOT SATISFIED`, and
  their validation reports say technical accuracy is not fully automated
  (Java duplicate checks also say `NEEDS_REVIEW`). The inventory uses
  record-level audit IDs, not these conflicting summary totals.
- Current difficulty distribution by raw subject:

  | Subject | Beginner | Intermediate | Advanced | Raw total |
  |---|---:|---:|---:|---:|
  | Python | 9 | 4 | 1 | 14 |
  | Java | 200 | 200 | 165 | 565 |
  | DSA | 30 | 4 | 0 | 34 |
  | C | 1 | 0 | 0 | 1 |
  | C++ | 0 | 1 | 2 | 3 |

- Existing splits remain unchanged: train 491, validation 64, test 62. The
  single C record is train-only; C++ has one record in each split. The existing
  baseline was reloaded from
  `../checkpoints/qa_baseline_20261206T162654Z/best_model.pt` and generated six
  tokens, but the output was incoherent. The production checkpoint
  `checkpoints/best_model.pt` remains absent and the experimental checkpoint
  is not used by the app.
- There are 6,588 processed PDF/text-corpus chunks across the
  `processed/subjects` artifacts. They are text chunks, not Q&A. The DSA open
  guide also has 88 extracted and 86 cleaned chunks; its recorded CC BY 4.0
  notice contains an “except where otherwise noted” clause and lacks a
  file-level third-party content audit. All these corpus chunks remain
  excluded from training and retrieval. In particular, 464 C chunks are from
  a prohibited PDF; 41 C++ chunks are license-unverified; and Full-Stack's
  847 chunks comprise 779 prohibited and 68 license-unverified chunks.
- The archived
  `backend/data/archive/old_dsa/prepzio_dsa_corpus.jsonl` contains 471 text
  chunks, not interview Q&A. It has no source URL, license, or audit-status
  fields and is excluded from active datasets.
- Chat now accepts the frontend's `session_id` and legacy `conversation_id`.
  With no production checkpoint it returns a relevant approved reference with
  source URL/license/attribution, or a clear no-match response. A live Java
  query returned the matching Java reference over HTTP 200.
- The chatbot resume analyzer now sends the required role form field and reads
  the backend's `analysis` response. A real analyzer test found and fixed an
  existing missing-key bug in experience scoring that caused HTTP 500. Both
  General and Python Developer resume analysis now return the expected shape.
- Technical interview questions still come from approved retrieval; General
  questions use fixed behavioral prompts. Both disclose their question and
  evaluation methods; answer scoring remains a lexical rubric, not semantic
  AI evaluation. No trained model is used for interview generation because
  the production checkpoint is missing and the isolated baseline is not
  usable.
- The resume upload route was exercised with a mocked embedding/index pipeline
  to avoid triggering an unverified external model download. Resume analysis
  itself was tested end-to-end through the API. Actual semantic resume-RAG
  embedding availability remains unverified.
- Supabase client integration is present and reads
  `VITE_SUPABASE_URL` / `VITE_SUPABASE_ANON_KEY`. `.env` and
  `frontend/.env.local` are ignored and untracked; their contents were not
  inspected, so runtime Supabase configuration is unverified.
- **11 backend tests pass**, and the frontend production build passes. No raw
  JSONL, PDFs, existing split files, or checkpoint files were modified.

## Executive status

- General interview mode now starts and completes through the frontend's
  existing multipart/JSON API contract.
- Technical scoring now compares answer evidence to approved reference-answer
  points. It identifies only a small, explicit set of opposite-term
  contradictions; it does not claim semantic grading.
- All 617 approved records in the 23 top-level raw JSONL files have been
  prepared into source-aware train/validation/test splits. Raw source files
  were not changed.
- A one-epoch, QA-only baseline trained from scratch, saved to an isolated
  checkpoint folder, loaded with its copied tokenizer, and generated output.
  Its output quality is not suitable for production.
- Eleven backend tests pass, the frontend production build succeeds, and the
  technical and general API workflows pass over the live Vite proxy.
- Full-size/pretrained model training and production model deployment remain
  incomplete.

## Dataset audit and splits

The top level of `backend/data/raw/` contains exactly **23 JSONL files**.
There were no JSON parse errors. Only five files contain records; the other 18
are empty:

| Raw subject file | Approved records |
|---|---:|
| `python.jsonl` | 14 |
| `java.jsonl` | 565 |
| `dsa.jsonl` | 34 |
| `c.jsonl` | 1 |
| `cpp.jsonl` | 3 |
| **Total** | **617** |

Approval was not inferred from raw files: the Python, Java, and DSA raw IDs
were matched against their audit JSONL rows requiring both audit and
validation status `APPROVED`. The C/C++ raw IDs were matched to extracted
records and first-batch review decisions; C was included only with a passing
technical review, and C++ only with an approved review. No unapproved or
unmatched rows were included.

Deterministic seed: `20261206`. Related exact/near-duplicate questions and
exact same-subject answers remain in one split. Groups are apportioned within
each source to approximate 80/10/10; sources therefore occur in multiple
splits, rather than being held out wholesale. This prevents related-Q&A-group
leakage but does **not** provide source-independent evaluation: Python and Java
each have one source represented in all three splits, so their held-out scores
do not measure generalization to unseen sources.

| Split | Records | Per-subject counts |
|---|---:|---|
| Train | 491 | Java 452; DSA 26; Python 11; C++ 1; C 1 |
| Validation | 64 | Java 57; DSA 4; Python 2; C++ 1 |
| Test | 62 | Java 56; DSA 4; Python 1; C++ 1 |

All **615 related-question groups** were verified to be wholly within a
single split. The single C record is train-only, so C generalization cannot be
measured from this split. C++ has one record in each split.

Generated files:

- `backend/data/training/approved_qa_splits/train.jsonl`
- `backend/data/training/approved_qa_splits/validation.jsonl`
- `backend/data/training/approved_qa_splits/test.jsonl`
- Matching `train.txt`, `validation.txt`, and `test.txt` instruction-formatted
  files, kept separate from pretraining text.
- `backend/data/training/approved_qa_splits/manifest.json`
- Builder: `backend/training/prepare_approved_qa_splits.py`

The earlier role retrieval datasets were preserved and not overwritten.

## Tokenizer and training pipeline feasibility

Verified tokenizer: `backend/data/processed/tokenizer.json`, vocabulary size
**8,000**; special token IDs are PAD 0, UNK 1, BOS 2, EOS 3, USER 4, ASSISTANT
5, SYSTEM 6. The baseline uses the same vocabulary and saved a copy of that
tokenizer next to its checkpoint.

The existing model default is `max_seq_len=512`, `d_model=256`, 8 heads, 6
layers, and `d_ff=1024`. The approved QA records encode to as many as 2,076
tokens; at the baseline block size of 128, **429 of 617** records exceed one
block (train 339, validation 45, test 45). They are streamed into 128-token
blocks by the existing loader, not truncated, but long answers do not fit in
one context window.

Pipeline findings:

- `backend/training/pretrain.py`: the existing
  `pretraining_train.txt` and `pretraining_validation.txt` exist, and the
  tokenizer is available, so its script can technically start. However, the
  available text files have no verified source/approval manifest, and
  `prepare_dataset.py` reads raw JSONL/TXT without filtering audit status and
  randomly splits documents. That path was not run and is not considered safe
  approved-only training input.
- `backend/training/finetune.py`: **not runnable** as configured because
  `backend/data/instruction/train.txt`,
  `backend/data/instruction/validation.txt`, and the default
  `checkpoints/best_model.pt` were missing. Fine-tuning requires a pretrained
  checkpoint.
- A separate small baseline runner was added at
  `backend/training/run_qa_baseline.py`. It trains from scratch using only the
  approved QA split text and does not mix in pretraining text.

### Baseline experiment

Run: `20261206T162654Z`, CPU, 1 epoch, batch size 8, block/max sequence 128,
learning rate `0.0003`, seed `20261206`. Reduced model: vocabulary 8,000,
`d_model=64`, 4 heads, 2 layers, `d_ff=128`, dropout 0.1.

- Train loss: **7.8576**
- Validation loss: **6.9004**
- Held-out test loss: **6.8418**
- Held-out perplexity: **936.14**
- Dataset loader windows: train 844, validation 106, test 111.
- Checkpoint loaded successfully with the copied tokenizer and generated six
  tokens. The sample output was incoherent punctuation; this verifies
  compatibility, not useful generation quality.

Files are isolated at
`backend/checkpoints/qa_baseline_20261206T162654Z/`:
`best_model.pt`, `epoch_1.pt`, `latest_model.pt`, `tokenizer.json`, and
`run_metadata.json`. The production `checkpoints/best_model.pt` path was not
created or overwritten. This smoke baseline is not a production checkpoint and
does not establish model quality.

## General interview and answer evaluation

The 422 was caused by `/interview/start` rejecting every `mode` other than
`technical`, while the existing frontend sends `mode=general` for general
interviews. The endpoint now accepts both modes. Technical mode remains
role-filtered to approved technical Q&A; general mode uses five fixed
behavioral prompts with a separate weighted evidence-cue rubric.

Technical feedback now returns:

- `score` from 0 to 10.
- `correct_points`: reference points with sufficient keyword evidence.
- `missing_points`: reference points not matched by the rubric.
- `incorrect_statements`: sentences with an explicitly detected opposite
  term, limited to mutable/immutable, ordered/unordered,
  synchronous/asynchronous, case-sensitive/case-insensitive, and
  platform-independent/platform-dependent.
- Feedback, rubric text, and `evaluation_method`.

General feedback returns the same score/points fields, but describes
behavioral-rubric evidence. It does not claim factual correctness. Both paths
state their keyword limitations; they do not perform semantic AI evaluation,
and no code is executed.

The frontend now displays coverage limitations and point-level feedback. Its
session “End interview” action calls the API and displays the returned
summary.

## Test and live integration results

Configured backend framework: Python `unittest`.

| Backend tests | Result |
|---:|---|
| Total | 11 |
| Passed | 11 |
| Failed | 0 |
| Errors | 0 |

The suite covers technical completion, Full-Stack coverage notice, Java
provenance, unsupported technical role, general-mode start/answer/next/end,
reference-point scoring with an explicit contradiction, chat session-ID and
retrieval fallback contracts, resume analysis for both frontend roles, and the
resume upload API contract.

`cd frontend && npm run build` **passed** with Vite 8.3.8. The build prints
non-fatal Lightning CSS warnings for existing `@theme` and `@tailwind` rules.
An initial `npm run build` from the repository root failed because no root
`package.json` exists; running the command from `frontend/` fixed it.
The modified interview component passes the project-local ESLint command.
The targeted `npx eslint src/chat.jsx` check still reports two existing,
unrelated issues in that component: `src/chat.jsx:14` (unused
`PanelLeftClose`) and `src/chat.jsx:237` (`useStarterPrompt` called inside a
callback). Workspace-wide lint also reports `src/api.js:10`
(`preserve-caught-error`). These existing findings were not changed.

Live API requests were exercised through `http://localhost:5173/api/v1`:

| Workflow | Start | Answer feedback | Next question | End summary | Coverage |
|---|---:|---:|---:|---:|---|
| Python Developer technical | 200 | 200; 8/10, 11 matched, 2 missing, 0 flagged | Yes | 200 | Yes |
| Java Developer technical | 200 | 200; 10/10, 4 matched, 0 missing, 0 flagged | Yes | 200 | Yes |
| Full Stack Developer technical | 503; no approved role records | Not reached | Not reached | Not reached | Yes; HTML/CSS/JavaScript/React absent and unverified corpus excluded |
| Software Developer general | 200 | 200; 10/10 by behavioral cue rubric | Yes | 200 | Yes; behavioral rubric disclosed |

The Python live test submitted the selected reference answer truncated to the
API's 10,000-character answer limit; its 8/10 reflects the two points not
present in that truncated request. The Java and Full Stack tests submitted
their selected reference answers. Scores are rule-based smoke-test results,
not independent human correctness assessments.

Live services responded at:

- FastAPI: `http://127.0.0.1:8000/health` (HTTP 200)
- React/Vite: `http://localhost:5173/` (HTTP 200)
- Vite API proxy: `http://localhost:5173/api/v1/status` (HTTP 200)

CORS preflight works for `http://localhost:5173` (HTTP 200). It returns HTTP
400 for `http://127.0.0.1:5173`, which is not an allowed origin; the default
Vite local URL and same-origin proxy work. No environment values were changed
or secrets exposed.

The interview HTTP workflows were exercised through Vite's proxy, but no
automated browser session was used; microphone permission and speech
recognition/TTS were not end-to-end tested.

## Startup and validation commands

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

Rebuild approved splits:

```bash
/home/codespace/.python/current/bin/python -m backend.training.prepare_approved_qa_splits
```

Refresh the inventory and reconciliation reports:

```bash
/home/codespace/.python/current/bin/python -m backend.training.build_dataset_manifest
```

Repeat the small QA-only baseline into a new timestamped folder:

```bash
/home/codespace/.python/current/bin/python -m backend.training.run_qa_baseline --epochs 1 --batch-size 8 --block-size 128
```

## Remaining limitations

1. The baseline's high test perplexity and incoherent sample show that one
   small epoch is not a usable model; no full-scale pretraining or
   fine-tuning has been completed.
2. The fine-tuning pipeline still needs a suitable pretrained checkpoint and
   explicit training configuration/data paths before production use.
3. General and technical scoring are transparent lexical heuristics, not
   semantic interview evaluation.
4. The Full Stack role has approved Backend/DBMS records only; HTML, CSS,
   JavaScript, and React coverage remains absent. The prohibited and
   license-unverified corpus remains excluded.
5. Python DBMS Q&A remains unavailable, and the single C record is insufficient
   for a meaningful C test split.
6. Sessions remain in process memory and are lost when FastAPI restarts.

No original raw/approved datasets, corpus files, or existing production
checkpoints were overwritten.
