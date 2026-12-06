
import json
import re
import hashlib
from pathlib import Path

import fitz  # pip install pymupdf

# ============================================
# PREPZIO - ALL SUBJECTS DATASET PREPROCESSOR
# ============================================

RAW_DIR = Path("backend/data/raw/subjects")
OUTPUT_DIR = Path("backend/data/processed/subjects")

CHUNK_SIZE = 1500
OVERLAP = 200
MIN_CHUNK_SIZE = 150

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def clean_text(text):
    text = text.replace("\x00", " ")
    text = re.sub(r"-\s*\n\s*", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def split_text(text):
    chunks = []
    start = 0

    while start < len(text):
        end = min(start + CHUNK_SIZE, len(text))

        if end < len(text):
            boundary = text.rfind(". ", start, end)

            if boundary > start + CHUNK_SIZE // 2:
                end = boundary + 1

        chunk = text[start:end].strip()

        if len(chunk) >= MIN_CHUNK_SIZE:
            chunks.append(chunk)

        if end >= len(text):
            break

        start = max(start + 1, end - OVERLAP)

    return chunks


def process_pdf(pdf_path, subject):
    records = []

    try:
        document = fitz.open(pdf_path)

        for page_index, page in enumerate(document):
            page_number = page_index + 1

            text = clean_text(page.get_text("text"))

            if len(text) < MIN_CHUNK_SIZE:
                continue

            chunks = split_text(text)

            for chunk_number, chunk in enumerate(chunks, 1):
                normalized = re.sub(
                    r"\W+", "", chunk.lower()
                )

                if not normalized:
                    continue

                record_id = hashlib.sha256(
                    (
                        subject + "|" +
                        pdf_path.name + "|" +
                        str(page_number) + "|" +
                        str(chunk_number) + "|" +
                        normalized
                    ).encode("utf-8")
                ).hexdigest()[:16]

                records.append({
                    "id": f"{subject}_{record_id}",
                    "subject": subject,
                    "text": chunk,
                    "source": pdf_path.name,
                    "source_page": page_number,
                    "chunk_number": chunk_number
                })

        document.close()

    except Exception as error:
        print(f"ERROR: {pdf_path.name}: {error}")

    return records


def process_subject(subject_dir):
    subject = subject_dir.name.lower()

    print(f"\n{'=' * 50}")
    print(f"SUBJECT: {subject.upper()}")
    print(f"{'=' * 50}")

    pdf_files = sorted(subject_dir.rglob("*.pdf"))

    if not pdf_files:
        print("No PDF files found. Skipping.")
        return 0

    all_records = []
    seen = set()

    for pdf_path in pdf_files:
        print(f"\nReading: {pdf_path.name}")

        records = process_pdf(pdf_path, subject)
        added = 0

        for record in records:
            normalized = re.sub(
                r"\W+", "", record["text"].lower()
            )

            if normalized in seen:
                continue

            seen.add(normalized)
            all_records.append(record)
            added += 1

        print(f"Extracted chunks: {len(records)}")
        print(f"Unique chunks: {added}")

    output_file = OUTPUT_DIR / f"prepzio_{subject}_corpus.jsonl"

    with output_file.open("w", encoding="utf-8") as file:
        for record in all_records:
            file.write(
                json.dumps(record, ensure_ascii=False) + "\n"
            )

    print(f"\nTotal records: {len(all_records)}")
    print(f"Saved: {output_file}")

    return len(all_records)


def main():
    if not RAW_DIR.exists():
        print(f"Raw data directory not found: {RAW_DIR}")
        return

    subject_dirs = sorted(
        path for path in RAW_DIR.iterdir()
        if path.is_dir()
    )

    if not subject_dirs:
        print("No subject folders found.")
        return

    total_records = 0
    processed_subjects = 0

    print("\nPREPZIO ALL-SUBJECTS PROCESSING STARTED")

    for subject_dir in subject_dirs:
        count = process_subject(subject_dir)

        if count > 0:
            processed_subjects += 1
            total_records += count

    print("\n" + "=" * 50)
    print("PREPZIO PROCESSING SUMMARY")
    print("=" * 50)
    print(f"Subject folders: {len(subject_dirs)}")
    print(f"Subjects processed: {processed_subjects}")
    print(f"Total unique chunks: {total_records}")
    print(f"Output directory: {OUTPUT_DIR}")
    print("=" * 50)


if __name__ == "__main__":
    main()
