import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from pypdf import PdfReader


ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "backend" / "data" / "raw"
OUTPUT_DIR = ROOT / "backend" / "data" / "processed" / "pdf_corpora"
CHUNK_SIZE = 1500
CHUNK_OVERLAP = 200
MIN_CHUNK_SIZE = 150
EXCLUDED_PDF_NAMES = {
    "the-full-stack-developer.pdf": (
        "PROHIBITED",
        "Existing source notes identify the book as all-rights-reserved.",
    ),
    "fullstack.pdf": (
        "LICENSE_UNVERIFIED",
        "Existing source notes report no verified license.",
    ),
}


def clean_text(text):
    text = unicodedata.normalize("NFKC", text or "").replace("\x00", " ")
    text = re.sub(r"-\s*\n\s*", "", text)
    return re.sub(r"\s+", " ", text).strip()


def chunk_text(text):
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + CHUNK_SIZE, len(text))
        if end < len(text):
            boundary = text.rfind(" ", start + CHUNK_SIZE // 2, end)
            if boundary > start:
                end = boundary
        chunk = text[start:end].strip()
        if len(chunk) >= MIN_CHUNK_SIZE:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = max(start + 1, end - CHUNK_OVERLAP)
    return chunks


def subject_for(path):
    relative = path.relative_to(RAW_DIR)
    if relative.parts[0] == "subjects" and len(relative.parts) > 2:
        subject = relative.parts[1]
    else:
        subject = relative.parts[0] if len(relative.parts) > 1 else path.stem
    return re.sub(r"[^a-z0-9]+", "_", subject.casefold()).strip("_")


def exact_key(text):
    return re.sub(r"\s+", " ", text).strip().casefold()


def main():
    pdf_files = sorted(path for path in RAW_DIR.rglob("*") if path.is_file() and path.suffix.casefold() == ".pdf")
    if not pdf_files:
        raise FileNotFoundError(f"No PDF datasets found under {RAW_DIR}")

    records_by_subject = defaultdict(dict)
    files_manifest = [
        {
            "file": path.relative_to(RAW_DIR).as_posix(),
            "status": "excluded",
            "license_status": EXCLUDED_PDF_NAMES[path.name.casefold()][0],
            "reason": EXCLUDED_PDF_NAMES[path.name.casefold()][1],
        }
        for path in pdf_files
        if path.name.casefold() in EXCLUDED_PDF_NAMES
    ]
    included_pdf_files = [
        path for path in pdf_files
        if path.name.casefold() not in EXCLUDED_PDF_NAMES
    ]
    for path in included_pdf_files:
        reader = PdfReader(str(path), strict=False)
        if reader.is_encrypted and not reader.decrypt(""):
            raise ValueError(f"Encrypted PDF cannot be processed: {path}")
        subject = subject_for(path)
        source_file = path.relative_to(RAW_DIR).as_posix()
        file_stats = {
            "file": source_file,
            "subject": subject,
            "pages": len(reader.pages),
            "text_pages": 0,
            "chunks_extracted": 0,
            "exact_duplicates_removed": 0,
        }
        for page_index, page in enumerate(reader.pages, 1):
            text = clean_text(page.extract_text() or "")
            if len(text) < MIN_CHUNK_SIZE:
                continue
            file_stats["text_pages"] += 1
            for chunk_number, chunk in enumerate(chunk_text(text), 1):
                file_stats["chunks_extracted"] += 1
                key = exact_key(chunk)
                source_entry = {
                    "source_file": source_file,
                    "source_page": page_index,
                    "chunk_number": chunk_number,
                }
                subject_records = records_by_subject[subject]
                if key in subject_records:
                    subject_records[key]["sources"].append(source_entry)
                    file_stats["exact_duplicates_removed"] += 1
                    continue
                identity = f"{subject}\n{source_file}\n{page_index}\n{chunk_number}\n{key}"
                record_id = f"{subject}_{hashlib.sha256(identity.encode()).hexdigest()[:16]}"
                subject_records[key] = {
                    "id": record_id,
                    "subject": subject,
                    "text": chunk,
                    "source": path.name,
                    "source_file": source_file,
                    "source_page": page_index,
                    "chunk_number": chunk_number,
                    "sources": [source_entry],
                }
        file_stats["status"] = (
            "processed" if file_stats["chunks_extracted"] else "no_extractable_text"
        )
        files_manifest.append(file_stats)

    subject_counts = {}
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for subject, by_text in sorted(records_by_subject.items()):
        output_path = OUTPUT_DIR / f"{subject}.jsonl"
        records = list(by_text.values())
        with output_path.open("w", encoding="utf-8") as handle:
            for record in records:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        subject_counts[subject] = {
            "records": len(records),
            "file": output_path.relative_to(ROOT).as_posix(),
        }

    unsupported_counts = Counter(
        path.suffix.casefold() or "[no extension]"
        for path in RAW_DIR.rglob("*")
        if path.is_file() and path.suffix.casefold() not in {".pdf", ".json", ".jsonl", ".csv", ".parquet"}
    )
    manifest = {
        "raw_directory": RAW_DIR.relative_to(ROOT).as_posix(),
        "pdf_files": len(pdf_files),
        "processed_pdf_files": len(included_pdf_files),
        "excluded_pdf_files": len(pdf_files) - len(included_pdf_files),
        "subjects": subject_counts,
        "total_unique_chunks": sum(item["records"] for item in subject_counts.values()),
        "unsupported_extensions": dict(sorted(unsupported_counts.items())),
        "files": files_manifest,
    }
    manifest_path = OUTPUT_DIR / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "pdf_files": len(pdf_files),
        "processed_pdf_files": len(included_pdf_files),
        "excluded_pdf_files": len(pdf_files) - len(included_pdf_files),
        "subjects": subject_counts,
        "total_unique_chunks": manifest["total_unique_chunks"],
        "manifest": manifest_path.relative_to(ROOT).as_posix(),
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
