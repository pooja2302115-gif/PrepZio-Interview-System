import json
import math
import random
import re
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

from backend.tokenizer.tokenizer import BPETokenizer


ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "backend" / "data" / "raw"
AUDIT_DIR = ROOT / "backend" / "data" / "audit"
PROCESSED_DIR = ROOT / "backend" / "data" / "processed"
OUTPUT_DIR = ROOT / "backend" / "data" / "training" / "approved_qa_splits"
EXPECTED_RAW_FILE_COUNT = 23
EXPECTED_APPROVED_COUNT = 617
SPLIT_RATIOS = {"train": 0.8, "validation": 0.1, "test": 0.1}
SUBJECT_FILES = {
    "python": "python.jsonl",
    "java": "java.jsonl",
    "dsa": "dsa.jsonl",
    "c": "c.jsonl",
    "cpp": "cpp.jsonl",
}


def read_jsonl(path):
    rows = []
    with path.open(encoding="utf-8") as file:
        for line_number, line in enumerate(file, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_number}: invalid JSON") from exc
            if not isinstance(row, dict):
                raise ValueError(f"{path}:{line_number}: record is not an object")
            rows.append(row)
    return rows


def approved_audit_rows(subject):
    return {
        row.get("id"): row
        for row in read_jsonl(AUDIT_DIR / f"{subject}_audited.jsonl")
        if row.get("audit_status") == "APPROVED"
        and row.get("validation_status") == "APPROVED"
    }


def reviewed_rows(subject):
    base = ROOT / "backend" / "data" / "processed" / subject
    extracted = {row.get("id"): row for row in read_jsonl(base / "extracted.jsonl")}
    reviews = {
        row.get("id"): row
        for row in read_jsonl(
            AUDIT_DIR / subject / "first_batch_review.jsonl"
        )
        if row.get("audit_status") == "APPROVED"
    }
    return {
        record_id: (record, review)
        for record_id, record in extracted.items()
        if (review := reviews.get(record_id)) is not None
        and review.get("technical_correctness") in {"PASSED", "APPROVED"}
    }


def load_approved_records():
    raw_files = sorted(RAW_DIR.glob("*.jsonl"))
    if len(raw_files) != EXPECTED_RAW_FILE_COUNT:
        raise ValueError(
            f"Expected {EXPECTED_RAW_FILE_COUNT} raw JSONL files directly under "
            f"{RAW_DIR}, found {len(raw_files)}."
        )

    audits = {
        subject: approved_audit_rows(subject)
        for subject in ("python", "java", "dsa")
    }
    reviews = {
        subject: reviewed_rows(subject)
        for subject in ("c", "cpp")
    }
    records = []
    rejected_or_unverified = Counter()

    for subject, filename in SUBJECT_FILES.items():
        raw_path = RAW_DIR / filename
        for row in read_jsonl(raw_path):
            record_id = row.get("id")
            if subject in audits:
                evidence = audits[subject].get(record_id)
                if evidence is None:
                    rejected_or_unverified[subject] += 1
                    continue
                approved_record = {
                    **row,
                    "audit_status": "APPROVED",
                    "validation_status": "APPROVED",
                    "approval_evidence": {
                        "audit_file": (
                            f"backend/data/audit/{subject}_audited.jsonl"
                        ),
                        "audit_reason": evidence.get("audit_reason"),
                        "technical_validation": evidence.get(
                            "technical_validation"
                        ),
                    },
                }
            else:
                evidence_pair = reviews[subject].get(record_id)
                if evidence_pair is None:
                    rejected_or_unverified[subject] += 1
                    continue
                extracted, review = evidence_pair
                approved_record = {
                    **row,
                    "audit_status": "APPROVED",
                    "validation_status": "APPROVED",
                    "approval_evidence": {
                        "extracted_file": (
                            f"backend/data/processed/{subject}/extracted.jsonl"
                        ),
                        "review_file": (
                            f"backend/data/audit/{subject}/first_batch_review.jsonl"
                        ),
                        "technical_correctness": review.get(
                            "technical_correctness"
                        ),
                        "technical_validation": extracted.get(
                            "technical_validation"
                        ),
                    },
                }
            if not row.get("question", "").strip() or not row.get(
                "answer", ""
            ).strip():
                raise ValueError(
                    f"Approved record {record_id} has an empty question or answer."
                )
            approved_record["source_key"] = (
                row.get("source_url") or row.get("source") or subject
            )
            records.append(approved_record)

    if len(records) != EXPECTED_APPROVED_COUNT:
        raise ValueError(
            f"Expected {EXPECTED_APPROVED_COUNT} audit-approved raw records, "
            f"found {len(records)}. Excluded rows by subject: "
            f"{dict(rejected_or_unverified)}."
        )
    ids = [row.get("id") for row in records]
    if len(set(ids)) != len(ids):
        raise ValueError("Approved raw records contain duplicate IDs.")
    return records, raw_files, rejected_or_unverified


def normalize(text):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9+#]+", " ", text.lower())).strip()


def question_tokens(text):
    return set(re.findall(r"[a-z0-9+#]{2,}", normalize(text)))


class DisjointSet:
    def __init__(self, size):
        self.parents = list(range(size))

    def find(self, item):
        while self.parents[item] != item:
            self.parents[item] = self.parents[self.parents[item]]
            item = self.parents[item]
        return item

    def union(self, left, right):
        left_root = self.find(left)
        right_root = self.find(right)
        if left_root != right_root:
            self.parents[right_root] = left_root


def group_related_records(records):
    groups = DisjointSet(len(records))
    exact_questions = {}
    exact_answers_by_subject = {}
    token_sets = []
    postings = defaultdict(set)

    for index, row in enumerate(records):
        question = normalize(row["question"])
        answer = normalize(row["answer"])
        source_subject = (row.get("subject") or "").lower()
        if question in exact_questions:
            groups.union(index, exact_questions[question])
        else:
            exact_questions[question] = index

        answer_key = (source_subject, answer)
        if answer and answer_key in exact_answers_by_subject:
            groups.union(index, exact_answers_by_subject[answer_key])
        elif answer:
            exact_answers_by_subject[answer_key] = index

        terms = question_tokens(row["question"])
        token_sets.append(terms)
        for term in terms:
            postings[term].add(index)

    for left, left_terms in enumerate(token_sets):
        candidates = set()
        for term in left_terms:
            candidates.update(postings[term])
        for right in candidates:
            if right <= left:
                continue
            if (records[left].get("subject") or "").lower() != (
                records[right].get("subject") or ""
            ).lower():
                continue
            right_terms = token_sets[right]
            union = left_terms | right_terms
            jaccard = len(left_terms & right_terms) / len(union) if union else 0
            similarity = SequenceMatcher(
                None,
                normalize(records[left]["question"]),
                normalize(records[right]["question"]),
            ).ratio()
            if jaccard >= 0.9 or similarity >= 0.94:
                groups.union(left, right)

    clustered = defaultdict(list)
    for index, row in enumerate(records):
        clustered[groups.find(index)].append(row)
    return list(clustered.values())


def apportion(total):
    exact = {
        split: total * ratio
        for split, ratio in SPLIT_RATIOS.items()
    }
    result = {split: math.floor(count) for split, count in exact.items()}
    remaining = total - sum(result.values())
    order = sorted(
        SPLIT_RATIOS,
        key=lambda split: exact[split] - result[split],
        reverse=True,
    )
    for split in order[:remaining]:
        result[split] += 1
    return result


def source_aware_split(records, seed=20261206):
    rng = random.Random(seed)
    groups = group_related_records(records)
    source_groups = defaultdict(list)
    for group in groups:
        source_keys = sorted({row["source_key"] for row in group})
        source_group_key = " | ".join(source_keys)
        source_groups[source_group_key].append(group)

    splits = {name: [] for name in SPLIT_RATIOS}
    for source_key in sorted(source_groups):
        source_buckets = source_groups[source_key]
        targets = apportion(sum(len(group) for group in source_buckets))
        if len(source_buckets) >= 3:
            for split in ("validation", "test"):
                if targets[split] == 0:
                    donor = max(
                        SPLIT_RATIOS,
                        key=lambda candidate: targets[candidate],
                    )
                    if targets[donor] > 1:
                        targets[donor] -= 1
                        targets[split] = 1
        rng.shuffle(source_buckets)
        source_buckets.sort(key=len, reverse=True)
        counts = Counter()
        for group in source_buckets:
            choices = list(SPLIT_RATIOS)
            rng.shuffle(choices)

            def cost(split):
                proposed = counts.copy()
                proposed[split] += len(group)
                return sum(
                    abs(proposed[name] - targets[name])
                    for name in SPLIT_RATIOS
                )

            selected = min(choices, key=cost)
            splits[selected].extend(group)
            counts[selected] += len(group)

    for name in splits:
        rng.shuffle(splits[name])
    return splits, groups


def training_text(record):
    return (
        f"Subject: {record.get('subject', '')}\n"
        f"Question: {record['question'].strip()}\n"
        f"Answer: {record['answer'].strip()}"
    )


def main():
    records, raw_files, excluded = load_approved_records()
    splits, related_groups = source_aware_split(records)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    tokenizer = BPETokenizer()
    manifest = {
        "status": "APPROVED_RECORDS_SPLIT",
        "raw_jsonl_file_count": len(raw_files),
        "approved_record_count": len(records),
        "seed": 20261206,
        "split_ratios": SPLIT_RATIOS,
        "grouping": (
            "Exact question duplicates, exact same-subject answers, and "
            "same-subject questions with token Jaccard >= 0.90 or string "
            "similarity >= 0.94 are kept in one split."
        ),
        "source_aware_method": (
            "Groups are apportioned separately within source URL/source label "
            "to approximate 80/10/10 while preserving related groups."
        ),
        "tokenizer": {
            "path": "backend/data/processed/tokenizer.json",
            "vocab_size": tokenizer.vocab_size,
            "special_token_ids": {
                "pad": tokenizer.pad_token_id,
                "unk": tokenizer.unk_token_id,
                "bos": tokenizer.bos_token_id,
                "eos": tokenizer.eos_token_id,
                "user": tokenizer.user_token_id,
                "assistant": tokenizer.assistant_token_id,
                "system": tokenizer.system_token_id,
            },
        },
        "max_sequence_length": 128,
        "excluded_raw_records_without_approval": dict(excluded),
        "splits": {},
        "source_counts": {},
        "related_group_count": len(related_groups),
    }

    for split_name, split_rows in splits.items():
        jsonl_path = OUTPUT_DIR / f"{split_name}.jsonl"
        text_path = OUTPUT_DIR / f"{split_name}.txt"
        jsonl_path.write_text(
            "".join(
                json.dumps(row, ensure_ascii=False) + "\n"
                for row in split_rows
            ),
            encoding="utf-8",
        )
        text_path.write_text(
            "\n\n".join(training_text(row) for row in split_rows) + "\n",
            encoding="utf-8",
        )
        token_lengths = [
            len(tokenizer.encode(training_text(row)))
            for row in split_rows
        ]
        manifest["splits"][split_name] = {
            "records": len(split_rows),
            "jsonl": str(jsonl_path.relative_to(ROOT)),
            "text": str(text_path.relative_to(ROOT)),
            "subject_counts": dict(sorted(Counter(
                row.get("subject", "unknown") for row in split_rows
            ).items())),
            "source_counts": dict(sorted(Counter(
                row["source_key"] for row in split_rows
            ).items())),
            "sequence_tokens": {
                "max": max(token_lengths, default=0),
                "records_longer_than_block_size": sum(
                    length > manifest["max_sequence_length"]
                    for length in token_lengths
                ),
            },
        }

    for row in records:
        manifest["source_counts"][row["source_key"]] = (
            manifest["source_counts"].get(row["source_key"], 0) + 1
        )

    manifest_path = OUTPUT_DIR / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(manifest, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
