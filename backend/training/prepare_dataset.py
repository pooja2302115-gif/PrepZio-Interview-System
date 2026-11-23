
import argparse
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "backend" / "data" / "raw"
PROCESSED_DIR = ROOT / "backend" / "data" / "processed"
INSTRUCTION_DIR = ROOT / "backend" / "data" / "instruction"

SAMPLES = [
    {
        "subject": "Python",
        "question": "What is a list in Python?",
        "answer": "A list is an ordered and mutable collection that stores multiple elements."
    },
    {
        "subject": "Python",
        "question": "What is a tuple?",
        "answer": "A tuple is an ordered collection that cannot be modified after creation."
    },
    {
        "subject": "DBMS",
        "question": "What is a primary key?",
        "answer": "A primary key uniquely identifies each record in a database table."
    },
    {
        "subject": "Operating Systems",
        "question": "What is a process?",
        "answer": "A process is a program currently being executed by the operating system."
    },
    {
        "subject": "Computer Networks",
        "question": "What is an IP address?",
        "answer": "An IP address is a logical address used to identify a device on a network."
    },
    {
        "subject": "Data Structures",
        "question": "What is a stack?",
        "answer": "A stack is a linear data structure that follows the Last In First Out principle."
    },
]


def extract_record(record):
    """Convert common Q&A and instruction JSON formats into training text."""
    if not isinstance(record, dict):
        return ""

    question = (
        record.get("question")
        or record.get("instruction")
        or record.get("prompt")
        or ""
    )
    answer = (
        record.get("answer")
        or record.get("output")
        or record.get("response")
        or record.get("completion")
        or ""
    )
    extra_input = record.get("input", "")
    subject = record.get("subject", "")

    if question and answer:
        return (
            f"Subject: {subject}\n"
            f"Question: {question}\n"
            f"Answer: {answer}"
        ).strip()

    content = (
        record.get("text")
        or record.get("content")
        or record.get("body")
        or answer
    )

    if content:
        return str(content).strip()

    if question:
        return f"{question}\n{extra_input}".strip()

    return ""


def read_file(path):
    documents = []

    try:
        if path.suffix.lower() == ".txt":
            text = path.read_text(encoding="utf-8", errors="ignore")
            if text.strip():
                documents.append(text.strip())

        elif path.suffix.lower() == ".jsonl":
            with path.open(encoding="utf-8", errors="ignore") as file:
                for line in file:
                    try:
                        record = json.loads(line)
                        text = extract_record(record)
                        if text:
                            documents.append(text)
                    except json.JSONDecodeError:
                        continue

    except OSError as exc:
        print(f"Skipping {path}: {exc}")

    return documents


def create_sample_data():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    sample_path = RAW_DIR / "prepzio_sample.jsonl"

    with sample_path.open("w", encoding="utf-8") as file:
        for record in SAMPLES:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")

    print(f"Created sample data: {sample_path}")


def split_documents(documents, validation_ratio=0.1, seed=42):
    random.Random(seed).shuffle(documents)

    if len(documents) < 2:
        return documents, []

    validation_count = max(1, int(len(documents) * validation_ratio))
    validation_count = min(validation_count, len(documents) - 1)

    return (
        documents[validation_count:],
        documents[:validation_count],
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--create-samples",
        action="store_true",
        help="Create a small sample JSONL dataset for testing."
    )
    parser.add_argument(
        "--validation-ratio",
        type=float,
        default=0.1
    )
    args = parser.parse_args()

    if not 0 < args.validation_ratio < 1:
        raise ValueError("validation-ratio must be between 0 and 1")

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    INSTRUCTION_DIR.mkdir(parents=True, exist_ok=True)

    if args.create_samples:
        create_sample_data()

    files = sorted(
        list(RAW_DIR.rglob("*.txt"))
        + list(RAW_DIR.rglob("*.jsonl"))
    )

    documents = []
    for path in files:
        documents.extend(read_file(path))

    # Remove duplicate documents while preserving order.
    documents = list(dict.fromkeys(
        text.strip() for text in documents if text.strip()
    ))

    if len(documents) < 2:
        raise RuntimeError(
            "At least two non-empty records are required. "
            "Run with --create-samples or add datasets to backend/data/raw."
        )

    train_docs, val_docs = split_documents(
        documents,
        args.validation_ratio
    )

    train_path = PROCESSED_DIR / "pretraining_train.txt"
    val_path = PROCESSED_DIR / "pretraining_validation.txt"

    train_path.write_text(
        "\n\n".join(train_docs) + "\n",
        encoding="utf-8"
    )
    val_path.write_text(
        "\n\n".join(val_docs) + "\n",
        encoding="utf-8"
    )

    print("Dataset preparation completed.")
    print(f"Unique documents: {len(documents)}")
    print(f"Training documents: {len(train_docs)}")
    print(f"Validation documents: {len(val_docs)}")
    print(f"Training file: {train_path}")
    print(f"Validation file: {val_path}")


if __name__ == "__main__":
    main()
