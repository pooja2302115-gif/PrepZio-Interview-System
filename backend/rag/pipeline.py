
from pathlib import Path
from uuid import uuid4

from backend.resume.parser import extract_resume_text
from backend.resume.chunker import split_into_chunks
from backend.rag.embeddings import ResumeEmbeddingModel
from backend.rag.vector_store import ResumeVectorStore
from backend.rag.retriever import ResumeRetriever


ROOT = Path(__file__).resolve().parents[2]
RESUME_DIR = ROOT / "backend" / "data" / "resumes" / "uploads"


class ResumeRAGPipeline:
    def __init__(self):
        self.embedding_model = ResumeEmbeddingModel()
        self.vector_store = ResumeVectorStore()
        self.retriever = ResumeRetriever()

        RESUME_DIR.mkdir(parents=True, exist_ok=True)

    def process_resume(self, file_path):
        resume_id = str(uuid4())

        resume_text = extract_resume_text(file_path)

        chunks = split_into_chunks(
            resume_text,
            chunk_size=500,
            overlap=80,
        )

        if not chunks:
            raise ValueError("No resume text chunks were generated.")

        embeddings = self.embedding_model.encode(chunks)

        self.vector_store.save(
            resume_id,
            chunks,
            embeddings,
        )

        return {
            "resume_id": resume_id,
            "total_chunks": len(chunks),
            "message": "Resume processed successfully.",
        }

    def ask_resume(self, resume_id, question, top_k=4):
        if not question.strip():
            raise ValueError("Question cannot be empty.")

        query_embedding = self.embedding_model.encode(
            [question]
        )[0]

        retrieved_chunks = self.retriever.retrieve(
            resume_id,
            query_embedding,
            top_k=top_k,
        )

        if not retrieved_chunks:
            return {
                "resume_id": resume_id,
                "question": question,
                "context": "",
                "sources": [],
                "message": "No relevant resume information found.",
            }

        context = "\n\n".join(
            item["text"] for item in retrieved_chunks
        )

        return {
            "resume_id": resume_id,
            "question": question,
            "context": context,
            "sources": retrieved_chunks,
            "message": (
                "Relevant resume information retrieved. "
                "Connect the custom LLM to generate a natural-language answer."
            ),
        }
