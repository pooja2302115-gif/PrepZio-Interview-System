
from pathlib import Path

from pypdf import PdfReader
from docx import Document


SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}


def extract_resume_text(file_path: str) -> str:
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError("Resume file not found.")

    extension = path.suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError("Only PDF, DOCX and TXT files are supported.")

    if extension == ".pdf":
        reader = PdfReader(str(path))
        pages = []

        for page in reader.pages:
            pages.append(page.extract_text() or "")

        text = "\n".join(pages)

    elif extension == ".docx":
        document = Document(str(path))
        paragraphs = [p.text for p in document.paragraphs]

        for table in document.tables:
            for row in table.rows:
                paragraphs.append(
                    " | ".join(cell.text for cell in row.cells)
                )

        text = "\n".join(paragraphs)

    else:
        text = path.read_text(encoding="utf-8", errors="ignore")

    text = "\n".join(
        line.strip() for line in text.splitlines() if line.strip()
    )

    if not text.strip():
        raise ValueError(
            "No readable text found. The PDF may be scanned; OCR is not "
            "included in this version."
        )

    return text
