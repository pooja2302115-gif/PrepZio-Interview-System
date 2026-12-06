
from datetime import datetime, timezone
from pathlib import Path
import re
from uuid import uuid4

from backend.resume.parser import extract_resume_text
from backend.resume.analyzer import analyze_resume_text


from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.approved_retrieval import (
    available_subject_counts,
    filter_records,
    load_verified_records,
    rank_records,
    source_payload,
)
from backend.model.config import settings
from backend.model.service import generate_text, model_checkpoint_info
from backend.interview_demo import (
    router as interview_router,
)


ROOT = Path(__file__).resolve().parents[1]
UPLOAD_DIR = ROOT / "backend" / "data" / "resumes" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILE_SIZE = 5 * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}

resume_rag = None


def get_resume_rag():
    global resume_rag

    if resume_rag is None:
        from backend.rag.pipeline import ResumeRAGPipeline
        resume_rag = ResumeRAGPipeline()

    return resume_rag


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Computer Science Interview Preparation and Custom LLM API",
    debug=settings.DEBUG,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(interview_router, prefix="/api/v1")


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=10000)
    conversation_id: str | None = None
    session_id: str | None = None
    job_role: str | None = Field(default=None, max_length=100)
    subject: str | None = Field(default=None, max_length=100)
    difficulty: str | None = Field(default=None, max_length=20)


class ChatResponse(BaseModel):
    message: str
    response: str
    conversation_id: str | None
    session_id: str
    model: str
    model_status: str
    source: dict[str, str | None] | None = None


class ResumeQuestionRequest(BaseModel):
    resume_id: str
    question: str = Field(..., min_length=1, max_length=3000)
    top_k: int = Field(default=4, ge=1, le=10)


@app.get("/")
async def home():
    return {
        "application": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "message": "PrepZio API is running",
        "documentation": "/docs",
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "application": settings.APP_NAME,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/v1/status")
async def system_status():
    model_info = model_checkpoint_info()
    checkpoint_path = model_info["checkpoint"]
    checkpoint_available = model_info["available"]
    experimental_checkpoints = list(
        (ROOT / "backend" / "checkpoints").glob("qa_baseline_*/best_model.pt")
    )

    return {
        "application": settings.APP_NAME,
        "model": settings.MODEL_NAME,
        "model_status": (
            "checkpoint_available" if checkpoint_available
            else "checkpoint_missing"
        ),
        "model_checkpoint": (
            checkpoint_path.relative_to(ROOT).as_posix()
            if checkpoint_path else None
        ),
        "model_training_mode": model_info["training_mode"],
        "experimental_checkpoint": (
            "preserved" if experimental_checkpoints else "not_found"
        ),
        "user_facing_chat": (
            "local_model_grounded_by_approved_data"
            if checkpoint_available else "approved_data_retrieval_only"
        ),
        "resume_rag": "configured_not_loaded",
        "resume_analysis": "available",
        "chat_fallback": "approved_data_retrieval",
        "interview_mode": "approved_data_retrieval_and_heuristic_evaluation",
        "message": (
            "Chat uses the local model with an approved reference when a "
            "checkpoint is available. Model quality is experimental; interview "
            "scores remain reference-based heuristic scores."
        ),
    }


def retrieve_chat_reference(
    message,
    job_role=None,
    subject=None,
    difficulty=None,
    records=None,
):
    mode_match = re.match(r"^\[([^\]]+)\]\s*", message)
    mode = mode_match.group(1).strip().lower() if mode_match else ""
    query = message[mode_match.end():] if mode_match else message

    if mode in {"hr interview", "resume checker"}:
        return None

    if mode == "dsa practice" and subject is None:
        subject = "DSA"
    candidates = filter_records(
        records if records is not None else load_verified_records(),
        role=job_role,
        subject=subject,
        difficulty=difficulty,
    )
    return rank_records(candidates, query)


@app.post("/api/v1/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    session_id = request.session_id or request.conversation_id or str(uuid4())
    try:
        all_records = load_verified_records()
        reference = retrieve_chat_reference(
            request.message,
            job_role=request.job_role,
            subject=request.subject,
            difficulty=request.difficulty,
            records=all_records,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Approved-data retrieval is unavailable: {exc}",
        ) from exc

    if reference is None:
        mode_match = re.match(r"^\[([^\]]+)\]\s*", request.message)
        mode = mode_match.group(1).strip().lower() if mode_match else ""
        if mode in {"hr interview", "resume checker"}:
            scope_message = (
                "This chat mode has no approved reference collection. "
                "No answer was generated."
            )
        else:
            scope = filter_records(
                all_records,
                role=request.job_role,
                subject=(
                    request.subject
                    or (
                        "DSA"
                        if mode == "dsa practice"
                        else None
                    )
                ),
                difficulty=request.difficulty,
            )
            counts = available_subject_counts(scope)
            coverage = ", ".join(
                f"{name}: {count}" for name, count in counts.items()
            ) or "none"
            scope_message = (
                "No sufficiently relevant approved reference answer was found. "
                f"Available verified subjects in this filter: {coverage}. "
                "No unsupported answer was generated."
            )
        fallback_response = (
            f"{scope_message} The local model was not used because no approved "
            "reference matched this request."
        )
        status = "retrieval_fallback_no_match"
        source = None
        model_name = "Approved-data guard"
    else:
        mode_match = re.match(r"^\[([^\]]+)\]\s*", request.message)
        mode = mode_match.group(1).strip() if mode_match else "technical interview"
        query = request.message[mode_match.end():] if mode_match else request.message
        prompt = (
            "[SYSTEM]\n"
            "Answer the user using only the approved reference context. "
            "If the context does not answer the question, say so. Keep the "
            "answer concise and do not claim the reference is your own work.\n"
            "[USER]\n"
            f"Mode: {mode}\nQuestion: {query}\n"
            f"Approved reference question: {reference['question']}\n"
            f"Approved reference answer: {reference['answer']}\n"
            "[ASSISTANT]\n"
        )
        try:
            generated = generate_text(prompt, max_new_tokens=96)
        except FileNotFoundError as exc:
            raise HTTPException(
                status_code=503,
                detail=f"Local PrepZio model is unavailable: {exc}",
            ) from exc
        if not generated:
            raise HTTPException(
                status_code=503,
                detail="Local PrepZio model returned an empty chat response.",
            )
        fallback_response = (
            "Experimental local-model draft (verify technical details):\n\n"
            f"{generated}\n\n"
            f"Approved reference question: {reference['question']}\n\n"
            f"Approved reference answer:\n{reference['answer']}\n\n"
            f"Source: {reference['source_url']} ({reference['source_file']})\n"
            f"License: {reference['license']}\n"
            f"Attribution: {reference['attribution']}"
        )
        status = "custom_model_grounded_generation"
        source = source_payload(reference)
        model_name = settings.MODEL_NAME

    return ChatResponse(
        message=request.message,
        response=fallback_response,
        conversation_id=request.conversation_id or session_id,
        session_id=session_id,
        model=model_name,
        model_status=status,
        source=source,
    )


@app.get("/api/v1/subjects")
async def get_subjects():
    return {
        "subjects": [
            "Python",
            "Java",
            "C",
            "C++",
            "Data Structures",
            "DBMS",
            "Operating Systems",
            "Computer Networks",
            "Artificial Intelligence",
            "Machine Learning",
            "Web Development",
            "Blockchain",
        ]
    }


@app.post("/api/v1/resume/upload")
async def upload_resume(file: UploadFile = File(...)):
    original_name = file.filename or ""
    extension = Path(original_name).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only PDF, DOCX and TXT files are supported.",
        )

    resume_id = str(uuid4())
    saved_path = UPLOAD_DIR / f"{resume_id}{extension}"

    try:
        content = await file.read()

        if not content:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file is empty.",
            )

        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="Resume file must be 5 MB or smaller.",
            )

        saved_path.write_bytes(content)

        result = get_resume_rag().process_resume(str(saved_path))

        # Use the ID created by the pipeline as the public resume ID.
        if result["resume_id"] != resume_id:
            old_id = resume_id
            resume_id = result["resume_id"]
            saved_path.rename(UPLOAD_DIR / f"{resume_id}{extension}")

        return {
            "success": True,
            "resume_id": resume_id,
            "filename": Path(original_name).name,
            "total_chunks": result["total_chunks"],
            "message": "Resume uploaded and indexed successfully.",
        }

    except HTTPException:
        saved_path.unlink(missing_ok=True)
        raise

    except Exception as exc:
        saved_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=500,
            detail=f"Resume processing failed: {str(exc)}",
        )

    finally:
        await file.close()


@app.post("/api/v1/resume/ask")
async def ask_resume(request: ResumeQuestionRequest):
    try:
        result = get_resume_rag().ask_resume(
            resume_id=request.resume_id,
            question=request.question,
            top_k=request.top_k,
        )

        return {
            "success": True,
            **result,
        }

    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Resume not found. Upload the resume first.",
        )

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Resume retrieval failed: {str(exc)}",
        )


@app.post("/api/v1/resume/analyze")
async def analyze_resume(
    file: UploadFile = File(...),
    target_role: str = Form(...),
    job_description: str = Form(""),
):
    original_name = file.filename or ""
    extension = Path(original_name).suffix.lower()
    saved_path = None

    try:
        if extension not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail="Only PDF, DOCX and TXT files are supported.",
            )

        if not target_role.strip():
            raise HTTPException(
                status_code=400,
                detail="Please provide a target job role.",
            )

        content = await file.read()

        if not content:
            raise HTTPException(
                status_code=400,
                detail="The uploaded resume is empty.",
            )

        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="Resume file must be 5 MB or smaller.",
            )

        saved_path = UPLOAD_DIR / f"analysis_{uuid4()}{extension}"
        saved_path.write_bytes(content)

        resume_text = extract_resume_text(str(saved_path))

        analysis = analyze_resume_text(
            resume_text=resume_text,
            target_role=target_role,
            job_description=job_description,
        )

        return {
            "success": True,
            "filename": Path(original_name).name,
            "analysis": analysis,
        }

    except HTTPException:
        raise

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Resume analysis failed: {str(exc)}",
        )

    finally:
        if saved_path:
            saved_path.unlink(missing_ok=True)
        await file.close()
