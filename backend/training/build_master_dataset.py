import argparse
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BATCH_DIR = ROOT / "backend/data/raw/subjects/batches"
OUTPUT = ROOT / "backend/data/processed/prepzio_21000_master.jsonl"

TARGETS = {
    "Python": 1615,
    "Java": 1615,
    "C": 1615,
    "C++": 1615,
    "Data Structures & Algorithms": 1615,
    "OOPS": 1615,
    "DBMS": 1615,
    "Operating Systems": 1615,
    "Computer Networks": 1615,
    "Artificial Intelligence": 1615,
    "Machine Learning": 1615,
    "Web Development": 1615,
    "Blockchain": 1620,
}

DIFFICULTIES = {"beginner", "intermediate", "advanced"}


def normalize(text):
    return re.sub(r"\s+", " ", text.strip().lower())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--require-target",
        action="store_true",
        help="Fail unless all 21,000 target records are present."
    )
    args = parser.parse_args()

    files = sorted(BATCH_DIR.glob("*.jsonl"))
    if not files:
        raise SystemExit(
            f"No batch files found. Add JSONL files to: {BATCH_DIR}"
        )

    accepted = []
    seen_ids = set()
    seen_questions = set()
    counts = Counter()
    errors = []

    for path in files:
        with path.open(encoding="utf-8") as file:
            for line_number, line in enumerate(file, 1):
                if not line.strip():
                    continue

                location = f"{path.name}:{line_number}"

                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    errors.append(f"{location}: invalid JSON")
                    continue

                if not isinstance(record, dict):
                    errors.append(f"{location}: record must be an object")
                    continue

                required = [
                    "id", "subject", "topic", "question",
                    "answer", "difficulty", "question_type", "source"
                ]

                missing = [
                    key for key in required
                    if not isinstance(record.get(key), str)
                    or not record[key].strip()
                ]

                if missing:
                    errors.append(
                        f"{location}: missing/empty fields: {missing}"
                    )
                    continue

                subject = record["subject"].strip()
                if subject not in TARGETS:
                    errors.append(
                        f"{location}: unknown subject '{subject}'"
                    )
                    continue

                if record["difficulty"].lower() not in DIFFICULTIES:
                    errors.append(
                        f"{location}: invalid difficulty"
                    )
                    continue

                question = normalize(record["question"])
                answer = record["answer"].strip()
                record_id = record["id"].strip()

                if len(question) < 10 or len(answer) < 25:
                    errors.append(
                        f"{location}: question or answer is too short"
                    )
                    continue

                if record_id in seen_ids:
                    errors.append(
                        f"{location}: duplicate ID '{record_id}'"
                    )
                    continue

                if question in seen_questions:
                    errors.append(
                        f"{location}: duplicate question: "
                        f"{record['question'][:90]}"
                    )
                    continue

                seen_ids.add(record_id)
                seen_questions.add(question)
                counts[subject] += 1
                accepted.append(record)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT.open("w", encoding="utf-8") as file:
        for record in accepted:
            file.write(
                json.dumps(record, ensure_ascii=False) + "\n"
            )

    print("\n========== PREPZIO DATASET REPORT ==========")
    print(f"Batch files scanned: {len(files)}")
    print(f"Accepted records: {len(accepted)}")
    print(f"Unique IDs: {len(seen_ids)}")
    print(f"Unique exact questions: {len(seen_questions)}")

    print("\nSubject counts:")
    for subject, target in TARGETS.items():
        actual = counts[subject]
        print(f"{subject:32} {actual:5}/{target}")

    print(f"\nTotal target: {sum(TARGETS.values())}")
    print(f"Output: {OUTPUT}")

    if errors:
        print(f"\nValidation issues: {len(errors)}")
        for error in errors[:50]:
            print(" -", error)
        if len(errors) > 50:
            print(f" ... and {len(errors) - 50} more")

    complete = (
        len(accepted) == 21000
        and all(counts[s] == target for s, target in TARGETS.items())
        and not errors
    )

    if args.require_target and not complete:
        raise SystemExit(
            "\nTarget not reached. Master file is a partial dataset."
        )

    print(
        "\nSTATUS:",
        "21,000 target reached." if complete
        else "Partial dataset. More validated batches are needed."
    )


if __name__ == "__main__":
    main()
