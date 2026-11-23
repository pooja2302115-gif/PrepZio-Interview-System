
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
VECTOR_DIR = ROOT / "backend" / "data" / "resumes"


class ResumeVectorStore:
    def __init__(self):
        VECTOR_DIR.mkdir(parents=True, exist_ok=True)

    def save(self, resume_id, chunks, embeddings):
        if len(chunks) != len(embeddings):
            raise ValueError("Chunks and embeddings count do not match.")

        data = {
            "resume_id": resume_id,
            "chunks": chunks,
            "embeddings": embeddings,
        }

        file_path = VECTOR_DIR / f"{resume_id}.json"

        file_path.write_text(
            json.dumps(data, ensure_ascii=False),
            encoding="utf-8",
        )

        return file_path

    def load(self, resume_id):
        file_path = VECTOR_DIR / f"{resume_id}.json"

        if not file_path.exists():
            raise FileNotFoundError("Resume vector data not found.")

        return json.loads(file_path.read_text(encoding="utf-8"))

    def delete(self, resume_id):
        file_path = VECTOR_DIR / f"{resume_id}.json"

        if file_path.exists():
            file_path.unlink()
            return True

        return False
