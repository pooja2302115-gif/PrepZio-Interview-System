import argparse
import csv
import json
import re
from pathlib import Path
from collections import Counter, defaultdict


# --------------------------------------------------
# PATHS
# --------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "backend" / "data" / "raw"
PROCESSED_DIR = ROOT / "backend" / "data" / "processed"

SUPPORTED_EXTENSIONS = {".csv", ".parquet", ".jsonl", ".json"}

QUESTION_COLUMNS = [
    "question", "questions", "question_text", "prompt",
    "query", "problem", "instruction", "user_input",
]
ANSWER_COLUMNS = [
    "answer", "answers", "answer_text", "response",
    "solution", "solution_text", "completion", "output",
    "accepted_answer", "reference_answer",
]


# --------------------------------------------------
# TEXT HELPERS
# --------------------------------------------------

def value_to_text(value):
    """Convert common dataset cell values into readable text."""
    if value is None:
        return ""

    if isinstance(value, str):
        return value.strip()

    if isinstance(value, (int, float, bool)):
        return str(value)

    if isinstance(value, list):
        parts = [value_to_text(item) for item in value]
        return "\n".join(part for part in parts if part)

    if isinstance(value, dict):
        # Common conversational dataset formats
        for key in ("content", "text", "value", "answer", "question"):
            if key in value:
                return value_to_text(value[key])
        return json.dumps(value, ensure_ascii=False)

    return str(value).strip()


def normalize_text(text):
    """Normalize text for duplicate detection."""
    text = str(text or "").casefold().strip()
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def clean_text(text):
    """Clean excess whitespace while retaining paragraph breaks."""
    text = value_to_text(text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def find_column(fieldnames, possible_names):
    lookup = {
        str(name).strip().casefold(): name
        for name in fieldnames
        if name is not None
    }
    for name in possible_names:
        if name.casefold() in lookup:
            return lookup[name.casefold()]
    return None


# --------------------------------------------------
# DISCOVER INPUT FILES
# --------------------------------------------------

def get_data_files(subject):
    subject_folder = RAW_DIR / subject

    if not subject_folder.exists():
        raise FileNotFoundError(
            f"Subject folder not found: {subject_folder}\n"
            f"Create it and place your dataset files inside it."
        )

    # rglob also supports files placed in source subfolders.
    files = sorted(
        path for path in subject_folder.rglob("*")
        if path.is_file() and path.suffix.casefold() in SUPPORTED_EXTENSIONS
    )

    if not files:
        raise FileNotFoundError(
            f"No supported data files found inside: {subject_folder}\n"
            f"Supported formats: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )

    return files


# --------------------------------------------------
# READ EACH DATA FORMAT
# --------------------------------------------------

def read_csv_rows(file_path):
    with file_path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if not reader.fieldnames:
            raise ValueError("CSV has no header row.")
        for row in reader:
            yield row


def read_parquet_rows(file_path):
    try:
        import pandas as pd
    except ImportError as error:
        raise RuntimeError(
            "Parquet support requires pandas and pyarrow. Run:\n"
            "pip install pandas pyarrow"
        ) from error

    try:
        dataframe = pd.read_parquet(file_path)
    except ImportError as error:
        raise RuntimeError(
            "A Parquet engine is missing. Run:\n"
            "pip install pyarrow"
        ) from error

    for row in dataframe.to_dict(orient="records"):
        yield row


def unwrap_json_data(data):
    """Handle JSON arrays and common Hugging Face JSON wrappers."""
    if isinstance(data, list):
        return data

    if isinstance(data, dict):
        for key in ("data", "train", "records", "examples"):
            if isinstance(data.get(key), list):
                return data[key]

        # A single question/answer object
        if any(key in data for key in QUESTION_COLUMNS):
            return [data]

    raise ValueError(
        "JSON file must contain a list of records or an object "
        "with a data/train/records/examples list."
    )


def read_json_rows(file_path):
    if file_path.suffix.casefold() == ".jsonl":
        with file_path.open("r", encoding="utf-8-sig") as file:
            for line_number, line in enumerate(file, start=1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError as error:
                    raise ValueError(
                        f"Invalid JSON on line {line_number}: {error}"
                    ) from error
                if isinstance(row, dict):
                    yield row
        return

    with file_path.open("r", encoding="utf-8-sig") as file:
        data = json.load(file)

    for row in unwrap_json_data(data):
        if isinstance(row, dict):
            yield row


def iter_file_rows(file_path):
    extension = file_path.suffix.casefold()

    if extension == ".csv":
        yield from read_csv_rows(file_path)
    elif extension == ".parquet":
        yield from read_parquet_rows(file_path)
    elif extension in {".jsonl", ".json"}:
        yield from read_json_rows(file_path)
    else:
        raise ValueError(f"Unsupported file extension: {extension}")


# --------------------------------------------------
# QUALITY FLAGS
# --------------------------------------------------

def get_quality_flags(question, answer):
    flags = []

    if len(question.split()) < 3:
        flags.append("VERY_SHORT_QUESTION")

    if len(answer.split()) < 5:
        flags.append("VERY_SHORT_ANSWER")

    placeholders = [
        "placeholder", "lorem ipsum", "coming soon", "not available",
    ]
    combined = (question + " " + answer).casefold()

    if any(item in combined for item in placeholders):
        flags.append("POSSIBLE_PLACEHOLDER")

    return flags


# --------------------------------------------------
# PROCESS ONE SUBJECT
# --------------------------------------------------

def process_subject(subject):
    subject = subject.strip().lower()
    if not subject:
        raise ValueError("Subject name cannot be empty.")

    data_files = get_data_files(subject)

    print("\n===================================")
    print(f"PREPZIO DATASET: {subject.upper()}")
    print("===================================")

    # One normalized question maps to its distinct answers and metadata.
    grouped_questions = defaultdict(dict)

    total_records = 0
    empty_records = 0
    invalid_files = 0
    file_counts = Counter()

    for data_file in data_files:
        print(f"\nReading: {data_file.relative_to(RAW_DIR)}")

        try:
            rows = iter_file_rows(data_file)
            file_record_count = 0

            for row_number, row in enumerate(rows, start=1):
                total_records += 1
                file_record_count += 1

                if not isinstance(row, dict):
                    empty_records += 1
                    continue

                question_col = find_column(row.keys(), QUESTION_COLUMNS)
                answer_col = find_column(row.keys(), ANSWER_COLUMNS)

                if not question_col or not answer_col:
                    empty_records += 1
                    continue

                question = clean_text(row.get(question_col))
                answer = clean_text(row.get(answer_col))

                if not question or not answer:
                    empty_records += 1
                    continue

                question_key = normalize_text(question)
                answer_key = normalize_text(answer)

                if not question_key or not answer_key:
                    empty_records += 1
                    continue

                source = clean_text(row.get("source")) or data_file.stem
                license_name = (
                    clean_text(row.get("license"))
                    or clean_text(row.get("licence"))
                    or "NOT_SPECIFIED"
                )

                source_record = {
                    "source": source,
                    "license": license_name,
                    "file": data_file.name,
                    "row": row_number,
                }

                if question_key not in grouped_questions:
                    grouped_questions[question_key] = {
                        "question": question,
                        "answers": {},
                        "topics": set(),
                        "difficulties": set(),
                        "sources": [],
                    }

                group = grouped_questions[question_key]

                # Same question + same answer: retain only one answer.
                # Same question + different answer: keep both for merging.
                if answer_key not in group["answers"]:
                    group["answers"][answer_key] = answer

                # Keep provenance for each input row.
                group["sources"].append(source_record)

                topic = clean_text(row.get("topic"))
                if topic:
                    group["topics"].add(topic)

                difficulty = clean_text(row.get("difficulty"))
                if difficulty:
                    group["difficulties"].add(difficulty)

            file_counts[data_file.suffix.casefold()] += 1
            print(f"Read records: {file_record_count}")

        except (UnicodeDecodeError, json.JSONDecodeError, ValueError, RuntimeError) as error:
            print(f"Skipped {data_file.name}: {error}")
            invalid_files += 1

    if not grouped_questions:
        raise ValueError(
            "No usable question-answer records were found. "
            "Check that your files contain recognizable question and answer columns."
        )

    # --------------------------------------------------
    # WRITE JSONL
    # --------------------------------------------------

    output_folder = PROCESSED_DIR / subject
    output_folder.mkdir(parents=True, exist_ok=True)
    output_file = output_folder / f"prepzio_{subject}.jsonl"

    exact_duplicates = 0
    merged_questions = 0
    final_records = 0
    quality_counts = Counter()

    with output_file.open("w", encoding="utf-8") as jsonl_file:
        for number, group in enumerate(grouped_questions.values(), start=1):
            answers = list(group["answers"].values())

            if len(answers) > 1:
                merged_questions += 1

            exact_duplicates += len(group["sources"]) - len(answers)

            combined_answer = "\n\n".join(
                f"Answer {index}: {answer}"
                for index, answer in enumerate(answers, start=1)
            )

            question = group["question"]
            flags = get_quality_flags(question, combined_answer)

            for flag in flags:
                quality_counts[flag] += 1

            record = {
                "id": f"{subject}{number}",
                "subject": subject,
                "topic": sorted(group["topics"]),
                "question": question,
                "answer": combined_answer,
                "answer_count": len(answers),
                "difficulty": sorted(group["difficulties"]),
                "task_type": "interview_qa",
                "sources": group["sources"],
                "audit_flags": flags,
            }

            jsonl_file.write(
                json.dumps(record, ensure_ascii=False) + "\n"
            )
            final_records += 1

    # --------------------------------------------------
    # VALIDATE JSONL
    # --------------------------------------------------

    valid_records = 0
    ids = set()

    with output_file.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            try:
                record = json.loads(line)
                assert record["id"]
                assert record["subject"] == subject
                assert record["question"]
                assert record["answer"]

                if record["id"] in ids:
                    raise ValueError("Duplicate ID detected.")

                ids.add(record["id"])
                valid_records += 1

            except Exception as error:
                raise ValueError(
                    f"JSONL validation failed at line {line_number}: {error}"
                ) from error

    # --------------------------------------------------
    # FINAL REPORT
    # --------------------------------------------------

    print("\n========== PROCESSING COMPLETE ==========")
    print(f"Subject: {subject}")
    print(f"Supported files found: {len(data_files)}")
    print(f"Invalid files skipped: {invalid_files}")
    print(f"Input records: {total_records}")
    print(f"Empty/unusable records skipped: {empty_records}")
    print(f"Duplicate answer occurrences removed: {exact_duplicates}")
    print(f"Questions with merged answers: {merged_questions}")
    print(f"Final distinct questions: {final_records}")
    print(f"Valid JSONL records: {valid_records}")

    print("\nQuality flags:")
    if quality_counts:
        for flag, count in quality_counts.items():
            print(f"{flag}: {count}")
    else:
        print("No quality flags.")

    print(f"\nOutput file: {output_file}")
    print("\nID examples:")
    for number in range(1, min(3, final_records) + 1):
        print(f"{subject}{number}")


# --------------------------------------------------
# MAIN
# --------------------------------------------------

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="PrepZio subject dataset processor (CSV, Parquet, JSONL, JSON)"
    )
    parser.add_argument(
        "--subject",
        required=True,
        help="Subject folder name: java, python, c, dsa, dbms, etc.",
    )
    args = parser.parse_args()
    process_subject(args.subject)
