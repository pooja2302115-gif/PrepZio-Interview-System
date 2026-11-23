
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.model.config import settings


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


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=10000)
    conversation_id: str | None = None


class ChatResponse(BaseModel):
    message: str
    response: str
    conversation_id: str | None
    model: str
    model_status: str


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
    return {
        "application": settings.APP_NAME,
        "model": settings.MODEL_NAME,
        "model_status": "not_connected",
        "resume_rag": "available",
        "message": "Resume RAG is available. Custom LLM inference is not connected yet.",
    }


@app.post("/api/v1/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    return ChatResponse(
        message=request.message,
        response=(
            "The PrepZio Custom LLM inference engine is not connected yet."
        ),
        conversation_id=request.conversation_id,
        model=settings.MODEL_NAME,
        model_status="not_connected",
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
