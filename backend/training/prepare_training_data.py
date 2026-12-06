import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = ROOT / "backend" / "data" / "processed"
SUBJECT_DIRS = sorted(
    path for path in PROCESSED_DIR.iterdir()
    if path.is_dir() and (path / f"prepzio_{path.name}.jsonl").is_file()
)
SPLIT_DIR = PROCESSED_DIR / "training_splits"
PDF_CORPUS_DIR = PROCESSED_DIR / "pdf_corpora"
INSTRUCTION_DIR = ROOT / "backend" / "data" / "instruction"
INSTRUCTION_TASKS = (
    "technical_question_generation",
    "answer_evaluation",
    "score_generation",
    "feedback_generation",
    "missing_point_identification",
    "follow_up_question_generation",
)


def normalized(value):
    return re.sub(r"\s+", " ", str(value or "")).strip().casefold()


def read_subject_records():
    records = []
    for subject_dir in SUBJECT_DIRS:
        for path in sorted(subject_dir.glob("prepzio_*.jsonl")):
            with path.open(encoding="utf-8") as handle:
                for line_number, line in enumerate(handle, 1):
                    if not line.strip():
                        continue
                    try:
                        record = json.loads(line)
                    except json.JSONDecodeError as error:
                        raise ValueError(
                            f"{path}:{line_number}: invalid processed JSONL"
                        ) from error
                    if not record.get("id") or not record.get("question") or not record.get("answer"):
                        raise ValueError(f"{path}:{line_number}: missing ID, question, or answer")
                    records.append(record)
    if not records:
        raise RuntimeError("No processed subject Q&A records were found.")
    return records


def unique_examples(records):
    by_content = {}
    for record in records:
        key = (normalized(record["question"]), normalized(record["answer"]))
        if key in by_content:
            kept = by_content[key]
            kept["subjects"] = sorted(set(kept.get("subjects", [kept["subject"]])) | {record["subject"]})
            kept.setdefault("sources", []).extend(record.get("sources", []))
            continue
        item = dict(record)
        item["subjects"] = [record["subject"]]
        by_content[key] = item
    return list(by_content.values())


def split_key(record):
    content = f"{normalized(record['question'])}\n{normalized(record['answer'])}"
    return hashlib.sha256(content.encode()).hexdigest()


def split_examples(records):
    groups = defaultdict(list)
    for record in records:
        groups[split_key(record)].append(record)
    ordered = sorted(groups.items(), key=lambda item: item[0])
    total = len(ordered)
    if total < 2:
        raise RuntimeError("At least two unique Q&A records are required for a train/validation split.")
    train_end = max(1, int(total * 0.8))
    validation_end = max(train_end + 1, int(total * 0.9))
    validation_end = min(validation_end, total)
    partitions = {"train": [], "validation": [], "test": []}
    for index, (_, grouped_records) in enumerate(ordered):
        split = "train" if index < train_end else "validation" if index < validation_end else "test"
        partitions[split].extend(grouped_records)
    return partitions


def read_pdf_corpus_records():
    raw_pdf_files = [
        path for path in (ROOT / "backend" / "data" / "raw").rglob("*")
        if path.is_file() and path.suffix.casefold() == ".pdf"
    ]
    corpus_files = sorted(PDF_CORPUS_DIR.glob("*.jsonl"))
    if raw_pdf_files and not corpus_files:
        raise FileNotFoundError(
            "PDF corpora are missing. Run "
            "backend/training/prepare_pdf_corpora.py first."
        )

    by_text = {}
    for path in corpus_files:
        with path.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, 1):
                if not line.strip():
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as error:
                    raise ValueError(f"{path}:{line_number}: invalid corpus JSONL") from error
                if not record.get("id") or not record.get("text"):
                    raise ValueError(f"{path}:{line_number}: missing corpus ID or text")
                key = normalized(record["text"])
                if key in by_text:
                    kept = by_text[key]
                    kept.setdefault("sources", []).extend(record.get("sources", []))
                    kept.setdefault("source_files", []).append(record["source_file"])
                else:
                    item = dict(record)
                    item["source_files"] = [record["source_file"]]
                    by_text[key] = item
    records = list(by_text.values())
    for record in records:
        record["source_files"] = sorted({
            record["source_file"],
            *(source["source_file"] for source in record.get("sources", [])),
            *record["source_files"],
        })
    return records


def split_pdf_corpus(records):
    if not records:
        return {"train": [], "validation": [], "test": []}

    parents = {}

    def find(source_file):
        parents.setdefault(source_file, source_file)
        if parents[source_file] != source_file:
            parents[source_file] = find(parents[source_file])
        return parents[source_file]

    def union(left, right):
        left_root = find(left)
        right_root = find(right)
        if left_root != right_root:
            parents[right_root] = left_root

    for record in records:
        source_files = record["source_files"]
        for source_file in source_files:
            find(source_file)
        for source_file in source_files[1:]:
            union(source_files[0], source_file)

    components = defaultdict(list)
    for record in records:
        components[find(record["source_files"][0])].append(record)
    ordered = sorted(
        components.items(),
        key=lambda item: (-len(item[1]), hashlib.sha256(item[0].encode()).hexdigest()),
    )
    if len(ordered) < 3:
        raise RuntimeError(
            "At least three source-disjoint PDF groups are required for "
            "non-empty train, validation, and test splits."
        )
    targets = {
        "train": len(records) * 0.8,
        "validation": len(records) * 0.1,
        "test": len(records) * 0.1,
    }
    counts = Counter()
    partitions = {"train": [], "validation": [], "test": []}
    initial_splits = ("train", "validation", "test")
    for index, (_, component) in enumerate(ordered):
        if index < len(initial_splits):
            selected = initial_splits[index]
            partitions[selected].extend(component)
            counts[selected] += len(component)
            continue

        def cost(split):
            proposed = counts.copy()
            proposed[split] += len(component)
            return sum(
                ((proposed[name] - targets[name]) / max(targets[name], 1)) ** 2
                for name in targets
            )

        selected = min(targets, key=cost)
        partitions[selected].extend(component)
        counts[selected] += len(component)

    if any(not partitions[name] for name in ("validation", "test")):
        raise RuntimeError("PDF corpus split did not populate validation and test.")
    return partitions


def pretraining_text(record):
    subject = ", ".join(record.get("subjects", [record["subject"]]))
    return (
        f"Subject: {subject}\n"
        f"Question: {record['question'].strip()}\n"
        f"Answer: {record['answer'].strip()}"
    )


def corpus_training_text(record):
    sources = ", ".join(record.get("source_files", [record["source_file"]]))
    return (
        f"Subject: {record['subject']}\n"
        f"Source: {sources} page {record.get('source_page', '')}\n"
        f"Content: {record['text'].strip()}"
    )


def add_instruction(rows, record, task, instruction, input_text, output_text, supervision):
    rows.append({
        "id": f"instr_{task}_{record['id']}",
        "task": task,
        "instruction": instruction,
        "input": input_text,
        "output": output_text,
        "source_record_id": record["id"],
        "source_subject": record["subject"],
        "sources": record.get("sources", []),
        "supervision": supervision,
    })


def build_instruction_examples(partitions):
    partition_for_id = {
        record["id"]: split
        for split, records in partitions.items()
        for record in records
    }
    records = [
        record
        for split in ("train", "validation")
        for record in partitions[split]
    ]
    examples = []
    for record in records:
        subject = record.get("subjects", [record["subject"]])[0]
        question = record["question"].strip()
        answer = record["answer"].strip()
        topic = record.get("topic") or subject
        add_instruction(
            examples, record, "technical_question_generation",
            "Provide one technical interview question using the supplied subject and topic.",
            f"Subject: {subject}\nTopic: {topic}",
            question,
            "source_question_reformatted",
        )

        reference_only = {
            "score": 10,
            "correct_points": [answer],
            "missing_points": [],
            "incorrect_statements": [],
            "feedback": (
                "The candidate response exactly reproduces the supplied reference answer. "
                "This is a reference-only positive example, not a human evaluation label."
            ),
        }
        shared_input = (
            f"Subject: {subject}\nQuestion: {question}\n"
            f"Reference answer: {answer}\nCandidate answer: {answer}"
        )
        add_instruction(
            examples, record, "answer_evaluation",
            "Compare the candidate answer with the reference and return a JSON evaluation. "
            "Only reference-identical positive cases are available in this derived example.",
            shared_input,
            json.dumps(reference_only, ensure_ascii=False),
            "weak_reference_identity_pseudo_label",
        )
        add_instruction(
            examples, record, "score_generation",
            "Return a score from 0 to 10 by comparing the candidate answer with the reference.",
            shared_input,
            "10",
            "weak_reference_identity_pseudo_label",
        )
        add_instruction(
            examples, record, "feedback_generation",
            "Give concise constructive feedback based only on the supplied reference comparison.",
            shared_input,
            reference_only["feedback"],
            "weak_reference_identity_pseudo_label",
        )
        add_instruction(
            examples, record, "missing_point_identification",
            "List reference points missing from the candidate answer as a JSON array.",
            shared_input,
            "[]",
            "weak_reference_identity_pseudo_label",
        )

    followup_count = 0
    by_subject_topic = defaultdict(list)
    for record in records:
        key = (record["subject"], normalized(record.get("topic")))
        by_subject_topic[key].append(record)
    for record in records:
        candidates = by_subject_topic[(record["subject"], normalized(record.get("topic")))]
        next_record = next(
            (candidate for candidate in candidates if candidate["id"] != record["id"]),
            None,
        )
        if next_record is None:
            continue
        add_instruction(
            examples, record, "follow_up_question_generation",
            "Choose a relevant next technical interview question from the supplied source-grounded candidate questions.",
            (
                f"Previous question: {record['question']}\n"
                f"Previous reference answer: {record['answer']}\n"
                f"Candidate follow-up: {next_record['question']}"
            ),
            next_record["question"],
            "weak_same_subject_topic_retrieval_label",
        )
        followup_count += 1

    task_counts = defaultdict(lambda: defaultdict(int))
    for row in examples:
        source_split = partition_for_id.get(row["source_record_id"], "train")
        task_counts[row["task"]][source_split] += 1
        row["split"] = source_split
    return examples, task_counts, followup_count


def instruction_text(record):
    return (
        f"[SYSTEM]\n{record['instruction']}\n"
        f"[USER]\n{record['input']}\n"
        f"[ASSISTANT]\n{record['output']}"
    )


def write_jsonl(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def main():
    records = read_subject_records()
    unique = unique_examples(records)
    partitions = split_examples(unique)
    corpus_records = read_pdf_corpus_records()
    corpus_partitions = split_pdf_corpus(corpus_records)
    SPLIT_DIR.mkdir(parents=True, exist_ok=True)

    split_manifest = {
        "seed": "sha256-content-order",
        "ratios": {"train": 0.8, "validation": 0.1, "test": 0.1},
        "deduplication": "Exact normalized question+answer pairs are unique; their source records are retained together.",
        "splits": {},
        "subject_input_record_count": len(records),
        "unique_training_record_count": len(unique),
    }
    for split, rows in partitions.items():
        write_jsonl(SPLIT_DIR / f"{split}.jsonl", rows)
        text_path = SPLIT_DIR / f"{split}.txt"
        text_path.write_text(
            "\n\n".join(pretraining_text(row) for row in rows) + "\n",
            encoding="utf-8",
        )
        split_manifest["splits"][split] = {
            "records": len(rows),
            "qa_records": len(rows),
            "jsonl": (SPLIT_DIR / f"{split}.jsonl").relative_to(ROOT).as_posix(),
            "text": text_path.relative_to(ROOT).as_posix(),
            "subjects": dict(sorted(Counter(
                subject for row in rows for subject in row.get("subjects", [row["subject"]])
            ).items())),
        }
        corpus_rows = corpus_partitions[split]
        corpus_jsonl = SPLIT_DIR / f"corpus_{split}.jsonl"
        corpus_text = SPLIT_DIR / f"corpus_{split}.txt"
        write_jsonl(corpus_jsonl, corpus_rows)
        corpus_text.write_text(
            "\n\n".join(corpus_training_text(row) for row in corpus_rows) + "\n"
            if corpus_rows else "",
            encoding="utf-8",
        )
        pretraining_path = SPLIT_DIR / f"pretraining_{split}.txt"
        qa_text = text_path.read_text(encoding="utf-8").strip()
        corpus_text_body = corpus_text.read_text(encoding="utf-8").strip()
        pretraining_path.write_text(
            "\n\n".join(part for part in (qa_text, corpus_text_body) if part) + "\n",
            encoding="utf-8",
        )
        split_manifest["splits"][split].update({
            "corpus_records": len(corpus_rows),
            "pretraining_records": len(rows) + len(corpus_rows),
            "corpus_jsonl": corpus_jsonl.relative_to(ROOT).as_posix(),
            "corpus_text": corpus_text.relative_to(ROOT).as_posix(),
            "pretraining_text": pretraining_path.relative_to(ROOT).as_posix(),
            "pdf_source_files": sorted({
                source_file
                for row in corpus_rows
                for source_file in row["source_files"]
            }),
        })
    split_manifest["pdf_corpus_input_record_count"] = len(corpus_records)
    split_manifest["pdf_corpus_split_method"] = (
        "All chunks from one source PDF remain together. Duplicate chunks "
        "from multiple PDFs connect those source files into the same split."
    )

    instruction_examples, task_counts, followup_count = build_instruction_examples(partitions)
    instruction_train = [row for row in instruction_examples if row["split"] == "train"]
    instruction_validation = [row for row in instruction_examples if row["split"] == "validation"]
    task_dir = INSTRUCTION_DIR / "prepared"
    write_jsonl(task_dir / "train.jsonl", instruction_train)
    write_jsonl(task_dir / "validation.jsonl", instruction_validation)
    for name, rows in (("train", instruction_train), ("validation", instruction_validation)):
        (task_dir / f"{name}.txt").write_text(
            "\n\n".join(instruction_text(row) for row in rows) + "\n",
            encoding="utf-8",
        )

    instruction_manifest = {
        "status": "WEAKLY_DERIVED_EXAMPLES_PREPARED_NOT_HUMAN_ANNOTATED",
        "source": "Processed subject Q&A records only; no new technical facts or candidate-answer records were fabricated.",
        "task_coverage": {},
        "limitations": [
            "Evaluation, score, feedback, and missing-point targets are reference-identity positive examples only.",
            "There are no human-labeled incorrect or partial candidate answers, calibrated scores, or mistake annotations.",
            "Follow-up examples choose another existing question with the same subject/topic; they are weak retrieval labels, not human-annotated conversation turns.",
            "These data do not establish reliable semantic evaluation or general follow-up generation.",
        ],
        "train_examples": len(instruction_train),
        "validation_examples": len(instruction_validation),
    }
    for task in INSTRUCTION_TASKS:
        counts = task_counts.get(task, {})
        instruction_manifest["task_coverage"][task] = {
            "train": counts.get("train", 0),
            "validation": counts.get("validation", 0),
            "supervision": (
                "available_but_weak" if counts.get("train", 0) + counts.get("validation", 0)
                else "missing"
            ),
        }

    manifest_path = PROCESSED_DIR / "training_data_manifest.json"
    manifest_path.write_text(
        json.dumps(split_manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    task_manifest_path = task_dir / "manifest.json"
    task_manifest_path.write_text(
        json.dumps(instruction_manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "input_records": len(records),
        "unique_training_records": len(unique),
        "pdf_corpus_records": len(corpus_records),
        "splits": split_manifest["splits"],
        "instruction_examples": {
            "train": len(instruction_train),
            "validation": len(instruction_validation),
            "by_task": instruction_manifest["task_coverage"],
        },
        "followup_examples": followup_count,
        "manifests": [
            manifest_path.relative_to(ROOT).as_posix(),
            task_manifest_path.relative_to(ROOT).as_posix(),
        ],
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
