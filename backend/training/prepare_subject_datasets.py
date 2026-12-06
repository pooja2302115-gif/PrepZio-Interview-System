import csv
import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "backend" / "data" / "raw"
PROCESSED_DIR = ROOT / "backend" / "data" / "processed"
SUPPORTED_EXTENSIONS = {".csv", ".parquet", ".json", ".jsonl"}

QUESTION_FIELDS = (
    "question", "questions", "question_text", "prompt", "query",
    "problem", "instruction", "user_input",
)
ANSWER_FIELDS = (
    "answer", "answers", "answer_text", "response", "solution",
    "solution_text", "completion", "output", "accepted_answer",
    "reference_answer",
)
SUBJECT_ALIASES = {
    "ai": "ai",
    "artificial intelligence": "ai",
    "aiml": "aiml",
    "c++": "cpp",
    "computer networks": "networking",
    "data structures and algorithms": "dsa",
    "data structures & algorithms": "dsa",
    "machine learning": "ml",
    "operating systems": "operating_system",
    "web development": "web_development",
}


def clean_text(value):
    if value is None:
        return ""
    if isinstance(value, dict):
        for key in ("content", "text", "value", "answer", "question"):
            if key in value:
                return clean_text(value[key])
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        return "\n".join(filter(None, (clean_text(item) for item in value)))
    if not isinstance(value, str):
        value = str(value)
    value = unicodedata.normalize("NFKC", value)
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def field_value(record, fields):
    lookup = {str(key).strip().casefold(): key for key in record}
    for field in fields:
        key = lookup.get(field.casefold())
        if key is not None and record[key] not in (None, ""):
            return record[key]
    return None


def decode_answer(value, record):
    if not isinstance(value, dict):
        return clean_text(value)
    parts = []
    for key in ("sampleAnswer", "back", "text", "value", "expectedOutput"):
        if value.get(key) not in (None, ""):
            parts.append(clean_text(value[key]))
            break
    options = value.get("options")
    if isinstance(options, list):
        for option in options:
            if isinstance(option, dict):
                option_id = clean_text(option.get("id"))
                option_text = clean_text(option.get("text"))
                if option_text:
                    parts.append(f"{option_id}. {option_text}" if option_id else option_text)
        correct = value.get("correctOptionId")
        correct_many = value.get("correctOptionIds")
        if correct:
            parts.append(f"Correct option: {clean_text(correct)}")
        elif correct_many:
            parts.append("Correct options: " + ", ".join(map(clean_text, correct_many)))
    if value.get("code") and not any("Code:" in part for part in parts):
        parts.append("Code:\n" + clean_text(value["code"]))
    if value.get("buggyLines"):
        parts.append("Buggy lines: " + ", ".join(map(str, value["buggyLines"])))
    if not parts and value.get("correctOptionId"):
        parts.append("Correct option: " + clean_text(value["correctOptionId"]))
    explanation = clean_text(record.get("explanation"))
    if explanation:
        parts.append("Explanation:\n" + explanation)
    return "\n\n".join(part for part in parts if part)


def unpack_json(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("data", "train", "records", "examples", "questions"):
            if isinstance(data.get(key), list):
                return data[key]
        return [data]
    raise ValueError("JSON root must be an object or array.")


def read_rows(path):
    suffix = path.suffix.casefold()
    if suffix == ".jsonl":
        rows = []
        with path.open(encoding="utf-8-sig") as handle:
            for line_number, line in enumerate(handle, 1):
                if not line.strip():
                    continue
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError as error:
                    raise ValueError(f"{path}:{line_number}: invalid JSON: {error}") from error
        return rows
    if suffix == ".json":
        return unpack_json(json.loads(path.read_text(encoding="utf-8-sig")))
    if suffix == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as handle:
            return list(csv.DictReader(handle))
    if suffix == ".parquet":
        try:
            import pandas as pd
        except ImportError as error:
            raise RuntimeError(
                f"Cannot read {path}: install pandas and pyarrow for Parquet support."
            ) from error
        try:
            return pd.read_parquet(path).to_dict(orient="records")
        except ImportError as error:
            raise RuntimeError(
                f"Cannot read {path}: install pyarrow for Parquet support."
            ) from error
    raise ValueError(f"Unsupported structured file: {path}")


def subject_slug(value, path):
    value = clean_text(value)
    if not value:
        relative = path.relative_to(RAW_DIR)
        value = relative.parts[0] if len(relative.parts) > 1 else path.stem
    lowered = value.casefold()
    if lowered in SUBJECT_ALIASES:
        return SUBJECT_ALIASES[lowered]
    slug = re.sub(r"[^a-z0-9]+", "_", lowered).strip("_")
    return slug or "unknown"


def split_text_qa(value):
    text = clean_text(value)
    match = re.search(
        r"(?:^|\n)\s*question\s*:\s*(.*?)\s*(?:\n)\s*answer\s*:\s*(.*)$",
        text,
        flags=re.I | re.S,
    )
    if not match:
        return None, None
    return match.group(1).strip(), match.group(2).strip()


def to_record(row, path, row_number):
    if not isinstance(row, dict):
        return None, "non_object"
    question_value = field_value(row, QUESTION_FIELDS)
    answer_value = field_value(row, ANSWER_FIELDS)
    question = clean_text(question_value)
    if not answer_value and row.get("text"):
        question, answer = split_text_qa(row["text"])
    else:
        answer = decode_answer(answer_value, row)
    if not question or not answer:
        return None, "no_question_answer"

    subject = subject_slug(
        row.get("subject") or row.get("technologyName") or row.get("technology"),
        path,
    )
    source_file = path.relative_to(RAW_DIR).as_posix()
    record_id = clean_text(row.get("id"))
    if not record_id:
        identity = f"{subject}\n{source_file}\n{row_number}\n{question}\n{answer}"
        record_id = f"{subject}_{hashlib.sha256(identity.encode()).hexdigest()[:16]}"
    source = clean_text(row.get("source")) or source_file
    source_entry = {
        "source": source,
        "source_file": source_file,
        "row": row_number,
        "source_url": clean_text(row.get("source_url")) or None,
        "license": clean_text(row.get("license") or row.get("licence")) or None,
        "attribution": clean_text(row.get("attribution")) or None,
        "original_id": record_id,
    }

    record = dict(row)
    record.update({
        "id": record_id,
        "subject": subject,
        "topic": clean_text(row.get("topic")),
        "question": question,
        "answer": answer,
        "difficulty": clean_text(row.get("difficulty")),
        "task_type": clean_text(row.get("task_type") or row.get("question_type")),
        "source": source,
        "source_file": clean_text(row.get("source_file")) or source_file,
        "sources": [source_entry],
    })
    if row.get("source_url"):
        record["source_url"] = clean_text(row["source_url"])
    if row.get("license") or row.get("licence"):
        record["license"] = clean_text(row.get("license") or row.get("licence"))
    if row.get("attribution"):
        record["attribution"] = clean_text(row["attribution"])
    return record, None


def exact_key(record):
    return record["subject"], record["question"], record["answer"]


def main():
    if not RAW_DIR.is_dir():
        raise FileNotFoundError(f"Raw dataset directory does not exist: {RAW_DIR}")

    source_files = sorted(path for path in RAW_DIR.rglob("*") if path.is_file())
    structured = [path for path in source_files if path.suffix.casefold() in SUPPORTED_EXTENSIONS]
    unsupported_counts = Counter(path.suffix.casefold() or "[no extension]" for path in source_files if path.suffix.casefold() not in SUPPORTED_EXTENSIONS)
    grouped = defaultdict(dict)
    file_manifest = []

    for path in structured:
        rows = read_rows(path)
        file_stats = {
            "file": path.relative_to(RAW_DIR).as_posix(),
            "rows_read": len(rows),
            "records_normalized": 0,
            "exact_duplicates_removed": 0,
            "unusable_rows": 0,
        }
        unusable = Counter()
        for row_number, row in enumerate(rows, 1):
            record, reason = to_record(row, path, row_number)
            if record is None:
                file_stats["unusable_rows"] += 1
                unusable[reason] += 1
                continue
            file_stats["records_normalized"] += 1
            records = grouped[record["subject"]]
            key = exact_key(record)
            if key in records:
                records[key]["sources"].extend(record["sources"])
                file_stats["exact_duplicates_removed"] += 1
            else:
                records[key] = record
        file_stats["unusable_row_reasons"] = dict(sorted(unusable.items()))
        file_stats["status"] = (
            "processed" if file_stats["records_normalized"]
            else "no_question_answer_records"
        )
        file_manifest.append(file_stats)

    output_counts = {}
    for subject, by_key in sorted(grouped.items()):
        output_path = PROCESSED_DIR / subject / f"prepzio_{subject}.jsonl"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        rows = list(by_key.values())
        with output_path.open("w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        output_counts[subject] = {
            "records": len(rows),
            "file": output_path.relative_to(ROOT).as_posix(),
        }

    manifest = {
        "raw_directory": RAW_DIR.relative_to(ROOT).as_posix(),
        "supported_extensions": sorted(SUPPORTED_EXTENSIONS),
        "source_file_count": len(source_files),
        "structured_source_file_count": len(structured),
        "unsupported_source_file_count": len(source_files) - len(structured),
        "unsupported_extensions": dict(sorted(unsupported_counts.items())),
        "subjects": output_counts,
        "total_processed_records": sum(item["records"] for item in output_counts.values()),
        "source_files": file_manifest,
    }
    manifest_path = PROCESSED_DIR / "subject_processing_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "subjects": output_counts,
        "total_processed_records": manifest["total_processed_records"],
        "source_files": len(structured),
        "unsupported_files": manifest["unsupported_source_file_count"],
        "manifest": manifest_path.relative_to(ROOT).as_posix(),
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
