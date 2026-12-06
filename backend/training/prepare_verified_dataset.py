import json
import random
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from backend.training.prepare_approved_qa_splits import (
    AUDIT_DIR,
    RAW_DIR,
    ROOT,
    SUBJECT_FILES,
    approved_audit_rows,
    group_related_records,
    load_approved_records,
    read_jsonl,
    reviewed_rows,
)


PROCESSED_DIR = ROOT / "backend" / "data" / "processed" / "verified_qa"
SPLIT_DIR = ROOT / "backend" / "data" / "training" / "verified_qa_splits"
JAVA_SOURCE_DIR = RAW_DIR / "java" / "java-interview-questions"
EXPECTED_RAW_APPROVED = 617
EXPECTED_JAVA_ADDITIONS = 334
EXPECTED_JAVA_ELIGIBLE = 332
SPLIT_RATIOS = {"train": 0.8, "validation": 0.1, "test": 0.1}
SEED = 20261206
GENERATED_STATUSES = {
    "VERIFIED_APPROVALS_SOURCE_DISJOINT_SPLIT",
    "VERIFIED_APPROVALS_SOURCE_FILE_DISJOINT_SPLIT",
}


class DisjointSet:
    def __init__(self, size):
        self.parents = list(range(size))

    def find(self, item):
        if self.parents[item] != item:
            self.parents[item] = self.find(self.parents[item])
        return self.parents[item]

    def union(self, left, right):
        left_root = self.find(left)
        right_root = self.find(right)
        if left_root != right_root:
            self.parents[right_root] = left_root


def load_java_additions(raw_records):
    raw_java_ids = {
        row.get("id")
        for row in read_jsonl(RAW_DIR / "java.jsonl")
        if row.get("id")
    }
    approved_rows = [
        row
        for row in read_jsonl(AUDIT_DIR / "java_audited.jsonl")
        if row.get("audit_status") == "APPROVED"
        and row.get("validation_status") == "APPROVED"
    ]
    additions = [
        row for row in approved_rows if row.get("id") not in raw_java_ids
    ]
    if len(additions) != EXPECTED_JAVA_ADDITIONS:
        raise ValueError(
            f"Expected {EXPECTED_JAVA_ADDITIONS} additional approved Java "
            f"records, found {len(additions)}."
        )

    holds = {
        row.get("id")
        for row in read_jsonl(
            AUDIT_DIR / "java_additional_consolidation_review.jsonl"
        )
        if row.get("consolidation_status") == "NEEDS_REVIEW"
    }
    if not holds.issubset({row.get("id") for row in additions}):
        raise ValueError("A Java consolidation hold does not match an addition.")

    eligible = []
    for row in additions:
        if row.get("id") in holds:
            continue
        required = ("source_url", "source_file", "license", "attribution")
        if any(not row.get(field) for field in required):
            raise ValueError(
                f"Approved Java record {row.get('id')} has incomplete provenance."
            )
        source_file = JAVA_SOURCE_DIR / row["source_file"]
        if not source_file.is_file():
            raise FileNotFoundError(
                f"Missing cited Java source file for {row['id']}: {source_file}"
            )
        approved = dict(row)
        approved["source_key"] = row["source_url"]
        approved["split_source_key"] = (
            f"{row.get('source_id') or row['source_url']}::{row['source_file']}"
        )
        approved["approval_evidence"] = {
            "audit_file": "backend/data/audit/java_audited.jsonl",
            "audit_status": row["audit_status"],
            "validation_status": row["validation_status"],
            "audit_reason": row.get("audit_reason"),
            "technical_validation": row.get("technical_validation"),
            "consolidation_review": (
                "APPROVED_FOR_CONSOLIDATION; source audit approval preserved"
            ),
        }
        eligible.append(approved)

    if len(eligible) != EXPECTED_JAVA_ELIGIBLE:
        raise ValueError(
            f"Expected {EXPECTED_JAVA_ELIGIBLE} Java additions after holds, "
            f"found {len(eligible)}."
        )
    return eligible, sorted(holds), len(approved_rows)


def attach_raw_source_metadata(records):
    evidence_by_subject = {}
    for subject in ("python", "java", "dsa"):
        evidence_by_subject[subject] = approved_audit_rows(subject)
    for subject in ("c", "cpp"):
        evidence_by_subject[subject] = {
            record_id: pair[0]
            for record_id, pair in reviewed_rows(subject).items()
        }

    fields = ("source_id", "source_url", "source_file", "license", "attribution")
    for row in records:
        evidence = evidence_by_subject[row["subject"]].get(row["id"])
        if evidence is None:
            raise ValueError(f"Missing approval provenance for {row['id']}.")
        source_metadata = {
            field: evidence.get(field)
            for field in fields
            if evidence.get(field)
        }
        source_file = source_metadata.get("source_file")
        if not source_file:
            raise ValueError(f"Approved record {row['id']} has no source file.")
        for field, value in source_metadata.items():
            if not row.get(field):
                row[field] = value
        row["approval_source"] = source_metadata
        row["split_source_key"] = (
            f"{source_metadata.get('source_id') or source_metadata.get('source_url')}"
            f"::{source_file}"
        )


def split_by_source_and_related_group(records, seed=SEED):
    related_groups = group_related_records(records)
    record_indexes = {row["id"]: index for index, row in enumerate(records)}
    groups = DisjointSet(len(records))

    source_first = {}
    for index, row in enumerate(records):
        source_file_key = row.get("split_source_key")
        if not source_file_key:
            raise ValueError(f"Record {row.get('id')} has no source-file key.")
        if source_file_key in source_first:
            groups.union(index, source_first[source_file_key])
        else:
            source_first[source_file_key] = index

    for related_group in related_groups:
        indexes = [record_indexes[row["id"]] for row in related_group]
        for index in indexes[1:]:
            groups.union(indexes[0], index)

    components = defaultdict(list)
    for index, row in enumerate(records):
        components[groups.find(index)].append(row)
    source_components = list(components.values())
    if len(source_components) < 3:
        raise ValueError(
            "At least three source/related components are required for "
            "non-empty train, validation, and test splits."
        )

    rng = random.Random(seed)
    rng.shuffle(source_components)
    source_components.sort(key=len, reverse=True)

    total = len(records)
    targets = {
        split: total * ratio
        for split, ratio in SPLIT_RATIOS.items()
    }
    split_rows = {split: [] for split in SPLIT_RATIOS}
    split_source_files = {split: set() for split in SPLIT_RATIOS}
    split_counts = Counter()

    # Seed each partition with a distinct whole-source component.
    initial_splits = ("train", "validation", "test")
    for index, component in enumerate(source_components):
        if index < len(initial_splits):
            selected = initial_splits[index]
        else:
            def cost(split):
                proposed = split_counts.copy()
                proposed[split] += len(component)
                return sum(
                    ((proposed[name] - targets[name]) / max(targets[name], 1)) ** 2
                    for name in SPLIT_RATIOS
                )

            choices = list(SPLIT_RATIOS)
            rng.shuffle(choices)
            selected = min(choices, key=cost)

        split_rows[selected].extend(component)
        split_counts[selected] += len(component)
        split_source_files[selected].update(
            row["split_source_key"] for row in component
        )

    source_sets = list(split_source_files.values())
    if any(
        source_sets[left] & source_sets[right]
        for left in range(len(source_sets))
        for right in range(left + 1, len(source_sets))
    ):
        raise RuntimeError("Source-file leakage detected across dataset splits.")

    return split_rows, related_groups, source_components


def training_text(record):
    return (
        f"Subject: {record.get('subject', '')}\n"
        f"Question: {record['question'].strip()}\n"
        f"Answer: {record['answer'].strip()}"
    )


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )


def main():
    if PROCESSED_DIR.exists() or SPLIT_DIR.exists():
        manifest_path = SPLIT_DIR / "manifest.json"
        if not manifest_path.is_file():
            raise FileExistsError(
                "Verified dataset output already exists; refusing to overwrite it."
            )
        existing_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if existing_manifest.get("status") not in GENERATED_STATUSES:
            raise FileExistsError(
                "Existing split output was not generated by this script; "
                "refusing to overwrite it."
            )

    raw_records, raw_files, excluded = load_approved_records()
    if len(raw_records) != EXPECTED_RAW_APPROVED:
        raise ValueError(
            f"Expected {EXPECTED_RAW_APPROVED} approved raw records, "
            f"found {len(raw_records)}."
        )
    attach_raw_source_metadata(raw_records)

    java_additions, held_ids, java_audit_approved_count = load_java_additions(
        raw_records
    )
    records = raw_records + java_additions
    if len({row.get("id") for row in records}) != len(records):
        raise ValueError("Verified dataset contains duplicate record IDs.")

    by_subject = defaultdict(list)
    for row in records:
        by_subject[row["subject"]].append(row)
    unknown_subjects = set(by_subject) - set(SUBJECT_FILES)
    if unknown_subjects:
        raise ValueError(f"Unexpected subjects in verified dataset: {unknown_subjects}")

    splits, related_groups, source_components = split_by_source_and_related_group(
        records
    )

    for subject, rows in by_subject.items():
        write_jsonl(PROCESSED_DIR / f"{subject}.jsonl", rows)
    write_jsonl(PROCESSED_DIR / "all.jsonl", records)

    split_manifest = {
        "status": "VERIFIED_APPROVALS_SOURCE_FILE_DISJOINT_SPLIT",
        "record_count": len(records),
        "raw_approved_record_count": len(raw_records),
        "additional_java_approved_for_consolidation": len(java_additions),
        "java_audit_approved_count_including_holds": java_audit_approved_count,
        "held_java_record_ids": held_ids,
        "unverified_python_batches_included": 0,
        "raw_files_used": [
            str(path.relative_to(ROOT)) for path in raw_files
        ],
        "raw_excluded_without_approval": dict(excluded),
        "seed": SEED,
        "target_ratios": SPLIT_RATIOS,
        "split_method": (
            "All records sharing a source file, an exact question, an exact "
            "same-subject answer, or a same-subject near-duplicate question "
            "are assigned to one split. Entire source-file-connected "
            "components are held out together; repository URLs can recur "
            "across splits when their source files differ."
        ),
        "source_file_leakage_prevented": True,
        "repository_level_holdout": False,
        "related_group_count": len(related_groups),
        "source_file_connected_component_count": len(source_components),
        "subjects": {},
        "sources": {},
        "source_files": {},
        "splits": {},
    }

    for subject, rows in sorted(by_subject.items()):
        split_manifest["subjects"][subject] = {
            "records": len(rows),
            "difficulty_counts": dict(sorted(Counter(
                row.get("difficulty", "UNKNOWN") for row in rows
            ).items())),
        }

    for row in records:
        source_key = row["source_key"]
        split_manifest["sources"][source_key] = (
            split_manifest["sources"].get(source_key, 0) + 1
        )
        source_file_key = row["split_source_key"]
        split_manifest["source_files"][source_file_key] = (
            split_manifest["source_files"].get(source_file_key, 0) + 1
        )

    for split_name, rows in splits.items():
        rows.sort(key=lambda row: row["id"])
        write_jsonl(SPLIT_DIR / f"{split_name}.jsonl", rows)
        (SPLIT_DIR / f"{split_name}.txt").write_text(
            "\n\n".join(training_text(row) for row in rows) + "\n",
            encoding="utf-8",
        )
        split_manifest["splits"][split_name] = {
            "records": len(rows),
            "jsonl": str(
                (SPLIT_DIR / f"{split_name}.jsonl").relative_to(ROOT)
            ),
            "text": str(
                (SPLIT_DIR / f"{split_name}.txt").relative_to(ROOT)
            ),
            "subjects": dict(sorted(Counter(
                row["subject"] for row in rows
            ).items())),
            "sources": dict(sorted(Counter(
                row["source_key"] for row in rows
            ).items())),
            "source_file_groups": dict(sorted(Counter(
                row["split_source_key"] for row in rows
            ).items())),
        }

    split_manifest["training_eligible_record_count"] = len(records)
    split_manifest["created_at"] = datetime.now(timezone.utc).isoformat()
    (SPLIT_DIR / "manifest.json").write_text(
        json.dumps(split_manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(split_manifest, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
