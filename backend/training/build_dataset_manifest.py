import json
import re
import unicodedata
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "backend" / "data"
RAW_DIR = DATA_DIR / "raw"
AUDIT_DIR = DATA_DIR / "audit"
MANIFEST_DIR = DATA_DIR / "manifests"
SPLIT_MANIFEST = DATA_DIR / "training" / "approved_qa_splits" / "manifest.json"
ROLE_MANIFEST = DATA_DIR / "training" / "role_dataset_manifest.json"
EXPECTED_SUBJECT_COUNT = 23
STATUS_NAMES = ("approved", "needs_review", "rejected", "unverified")


def read_json(path):
    if not path.is_file():
        return {}
    with path.open(encoding="utf-8") as file:
        return json.load(file)


def read_jsonl(path):
    if not path.is_file():
        return []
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


def normalize_source_status(source):
    status = str(
        source.get("decision")
        or source.get("reuse_decision")
        or source.get("status")
        or ""
    ).upper()
    if status == "APPROVED":
        return "approved"
    if status in {"REJECTED", "PROHIBITED"}:
        return "rejected"
    if any(term in status for term in ("UNVERIFIED", "MANUAL", "PENDING", "REVIEW")):
        return "needs_review"
    return "unverified"


def subject_sources(subject):
    evidence = []
    source_paths = (
        MANIFEST_DIR / f"{subject}_sources.json",
        MANIFEST_DIR / f"{subject}_license_audit.json",
        AUDIT_DIR / subject / "source_approval.json",
    )
    for path in source_paths:
        data = read_json(path)
        for source in data.get("sources", []):
            evidence.append({
                "evidence_file": str(path.relative_to(ROOT)),
                "source_id": source.get("source_id"),
                "name": (
                    source.get("repository_or_document_name")
                    or source.get("name")
                    or source.get("filename")
                ),
                "url": (
                    source.get("repository_url")
                    or source.get("url")
                    or source.get("source_url")
                ),
                "license": source.get("license"),
                "attribution": (
                    source.get("attribution_requirements")
                    or source.get("attribution")
                ),
                "status": normalize_source_status(source),
                "reported_status": (
                    source.get("decision")
                    or source.get("reuse_decision")
                    or source.get("status")
                ),
            })
    return evidence


def processed_stage_counts(subject):
    directory = DATA_DIR / "processed" / subject
    return {
        path.name: len(read_jsonl(path))
        for path in sorted(directory.glob("*.jsonl"))
    }


def processed_corpus_artifacts():
    artifacts = []
    role_manifest = read_json(
        DATA_DIR / "training" / "role_dataset_manifest.json"
    )
    fullstack_statuses = role_manifest.get("fullstack_corpus", {}).get(
        "source_statuses", {}
    )
    for path in sorted((DATA_DIR / "processed").rglob("*.jsonl")):
        if path.parent.name != "subjects" and "books" not in path.parts:
            continue
        rows = read_jsonl(path)
        if not rows:
            continue
        sources = sorted({
            str(row.get("source") or row.get("source_file") or "Unknown")
            for row in rows
        })
        source_urls = sorted({
            str(row.get("source_url"))
            for row in rows
            if row.get("source_url")
        })
        claimed_licenses = sorted({
            str(row.get("license"))
            for row in rows
            if row.get("license")
        })
        if path.name == "prepzio_fullstack_corpus.jsonl":
            license_status = "MIXED_PROHIBITED_AND_UNVERIFIED"
            source_status_counts = fullstack_statuses
        elif "C Programming.pdf" in sources:
            license_status = "PROHIBITED"
            source_status_counts = {"PROHIBITED": len(rows)}
        elif "c++.pdf" in sources:
            license_status = "LICENSE_UNVERIFIED"
            source_status_counts = {"LICENSE_UNVERIFIED": len(rows)}
        elif any("CC BY 4.0" in license for license in claimed_licenses):
            license_status = "NEEDS_MANUAL_REVIEW"
            source_status_counts = {"NEEDS_MANUAL_REVIEW": len(rows)}
        else:
            license_status = "LICENSE_UNVERIFIED"
            source_status_counts = {"LICENSE_UNVERIFIED": len(rows)}
        artifacts.append({
            "file": str(path.relative_to(ROOT)),
            "record_count": len(rows),
            "record_kind": "text_corpus_chunks_not_QA",
            "source_files": sources,
            "source_urls": source_urls,
            "claimed_licenses": claimed_licenses,
            "license_status": license_status,
            "source_status_counts": source_status_counts,
            "training_eligible": False,
            "retrieval_eligible": False,
        })
    return artifacts


def nested_raw_batch_inventory():
    batch_dir = RAW_DIR / "subjects" / "batches"
    files = []
    records = []
    for path in sorted(batch_dir.rglob("*.jsonl")):
        rows = read_jsonl(path)
        records.extend(rows)
        files.append({
            "file": str(path.relative_to(ROOT)),
            "record_count": len(rows),
        })

    _, approval_ids = audit_pool("python")
    matched_approval_ids = sum(
        1
        for row in records
        if row.get("id")
        and row["id"] in (
            approval_ids["approved"]
            | approval_ids["needs_review"]
            | approval_ids["rejected"]
        )
    )
    source_labels = Counter(
        str(row.get("source") or "MISSING")
        for row in records
    )
    review_rows = read_jsonl(AUDIT_DIR / "python_batch_review.jsonl")
    review_counts = Counter(row.get("decision", "UNASSESSED") for row in review_rows)
    review_ids = {row.get("id") for row in review_rows if row.get("id")}
    return {
        "directory": str(batch_dir.relative_to(ROOT)),
        "files": files,
        "file_count": len(files),
        "record_count": len(records),
        "records_with_source_url": sum(bool(row.get("source_url")) for row in records),
        "records_with_license": sum(bool(row.get("license")) for row in records),
        "records_with_audit_status": sum(bool(row.get("audit_status")) for row in records),
        "records_matching_python_audit_ids": matched_approval_ids,
        "source_labels": dict(sorted(source_labels.items())),
        "review_file": str(
            (AUDIT_DIR / "python_batch_review.jsonl").relative_to(ROOT)
        ),
        "reviewed_record_count": len(review_rows),
        "review_ids_match_batch_ids": review_ids == {
            row.get("id") for row in records if row.get("id")
        },
        "decision_counts": dict(sorted(review_counts.items())),
        "near_duplicate_pairs": sorted({
            tuple(sorted((row.get("id"), peer)))
            for row in review_rows
            for peer in row.get("high_overlap_question_peers", [])
            if row.get("id") and peer
        }),
        "training_eligible": False,
        "eligibility_reason": (
            "These batch IDs do not match the Python audit pools, and the records "
            "lack source URLs, licenses, and audit decisions."
        ),
    }


def normalize_for_reconciliation(text):
    text = unicodedata.normalize("NFKC", str(text or "")).lower()
    text = re.sub(r"[`*_~]", "", text)
    return re.sub(r"[^\w+#]+", " ", text, flags=re.UNICODE).strip()


def question_tokens(text):
    return set(re.findall(r"[a-z0-9+#]{2,}", normalize_for_reconciliation(text)))


def jaccard(left, right):
    left_tokens = question_tokens(left)
    right_tokens = question_tokens(right)
    union = left_tokens | right_tokens
    return len(left_tokens & right_tokens) / len(union) if union else 0


def java_additional_reconciliation():
    raw_rows = read_jsonl(RAW_DIR / "java.jsonl")
    raw_ids = {row.get("id") for row in raw_rows if row.get("id")}
    approved_rows = [
        row
        for row in read_jsonl(AUDIT_DIR / "java_audited.jsonl")
        if row.get("audit_status") == "APPROVED"
        and row.get("validation_status") == "APPROVED"
    ]
    additions = [row for row in approved_rows if row.get("id") not in raw_ids]
    source_root = RAW_DIR / "java" / "java-interview-questions"
    source_texts = {}
    for row in additions:
        source_file = row.get("source_file")
        path = source_root / str(source_file or "")
        if source_file and source_file not in source_texts:
            source_texts[source_file] = (
                normalize_for_reconciliation(path.read_text(encoding="utf-8"))
                if path.is_file()
                else None
            )
    review_rows = read_jsonl(
        AUDIT_DIR / "java_additional_consolidation_review.jsonl"
    )
    review_by_id = {row.get("id"): row for row in review_rows if row.get("id")}
    raw_questions = {
        normalize_for_reconciliation(row.get("question"))
        for row in raw_rows
        if row.get("question")
    }
    source_files_present = sum(
        source_texts.get(row.get("source_file")) is not None
        for row in additions
    )
    question_matches = sum(
        bool(
            source_texts.get(row.get("source_file"))
            and normalize_for_reconciliation(row.get("question"))
            in source_texts[row["source_file"]]
        )
        for row in additions
    )
    answer_matches = sum(
        bool(
            source_texts.get(row.get("source_file"))
            and normalize_for_reconciliation(row.get("answer"))
            in source_texts[row["source_file"]]
        )
        for row in additions
    )
    exact_raw_question_duplicates = sum(
        normalize_for_reconciliation(row.get("question")) in raw_questions
        for row in additions
        if row.get("question")
    )
    near_duplicate_pairs_with_raw = sum(
        jaccard(addition.get("question"), raw.get("question")) >= 0.9
        for addition in additions
        for raw in raw_rows
    )
    near_duplicate_pairs_within_additions = sum(
        jaccard(
            additions[left].get("question"),
            additions[right].get("question"),
        ) >= 0.9
        for left in range(len(additions))
        for right in range(left + 1, len(additions))
    )
    addition_ids = {row.get("id") for row in additions if row.get("id")}
    hold_ids = {
        record_id
        for record_id, review in review_by_id.items()
        if record_id in addition_ids
        and review.get("consolidation_status") == "NEEDS_REVIEW"
    }
    eligible_ids = sorted(addition_ids - hold_ids)
    return {
        "source_url": (
            additions[0].get("source_url") if additions else None
        ),
        "license": additions[0].get("license") if additions else None,
        "attribution": additions[0].get("attribution") if additions else None,
        "raw_java_record_count": len(raw_rows),
        "approved_audit_record_count": len(approved_rows),
        "additional_approved_record_count": len(additions),
        "additional_record_ids_unique": len(addition_ids) == len(additions),
        "additional_records_with_required_provenance": sum(
            all(row.get(field) for field in (
                "source_url", "license", "attribution", "source_file"
            ))
            for row in additions
        ),
        "unique_cited_source_file_count": len(source_texts),
        "cited_source_files_present": source_files_present,
        "question_text_matches_cited_source": question_matches,
        "answer_text_matches_cited_source": answer_matches,
        "exact_question_duplicates_with_top_level_raw": exact_raw_question_duplicates,
        "question_jaccard_threshold": 0.9,
        "near_duplicate_pairs_with_top_level_raw": near_duplicate_pairs_with_raw,
        "near_duplicate_pairs_within_additions": near_duplicate_pairs_within_additions,
        "consolidation_status_counts": {
            "APPROVED_FOR_CONSOLIDATION": len(additions) - len(hold_ids),
            "NEEDS_REVIEW": len(hold_ids),
        },
        "consolidation_eligible_record_ids": eligible_ids,
        "consolidation_review_file": str(
            (AUDIT_DIR / "java_additional_consolidation_review.jsonl").relative_to(ROOT)
        ),
        "held_record_ids": sorted(hold_ids),
        "existing_audit_decisions_preserved": True,
        "training_eligible": False,
        "note": (
            "Eligible means suitable for a separate, provenance-preserving "
            "consolidated Q&A view; it does not change source audit decisions "
            "or start training."
        ),
    }


def archived_dataset_inventory():
    archive_dir = DATA_DIR / "archive"
    artifacts = []
    for path in sorted(archive_dir.rglob("*.jsonl")):
        rows = read_jsonl(path)
        if not rows:
            continue
        artifacts.append({
            "file": str(path.relative_to(ROOT)),
            "record_count": len(rows),
            "record_kind": "archived_text_chunks_not_QA",
            "has_source_url": any(row.get("source_url") for row in rows),
            "has_license": any(row.get("license") for row in rows),
            "has_audit_status": any(row.get("audit_status") for row in rows),
            "training_eligible": False,
        })
    return artifacts


def quality_report_reconciliation(subjects):
    findings = []
    for item in subjects:
        subject = item["subject"]
        final_report_path = MANIFEST_DIR / f"{subject}_final_report.json"
        validation_path = MANIFEST_DIR / f"{subject}_validation_report.json"
        final_report = read_json(final_report_path)
        validation = read_json(validation_path)
        if not final_report:
            continue
        reported_approved = final_report.get("approved_primary")
        audit_approved = item["audit_pool_counts"]["approved"]
        findings.append({
            "subject": subject,
            "final_report": str(final_report_path.relative_to(ROOT)),
            "reported_status": final_report.get("status"),
            "reported_extracted": final_report.get("extracted"),
            "reported_deduplicated": final_report.get("deduplicated"),
            "reported_approved_primary": reported_approved,
            "reported_needs_review": final_report.get("needs_review"),
            "reported_rejected": final_report.get("rejected"),
            "audit_pool_approved": audit_approved,
            "audit_pool_needs_review": item["audit_pool_counts"]["needs_review"],
            "audit_pool_rejected": item["audit_pool_counts"]["rejected"],
            "approval_count_matches_audit_pool": reported_approved == audit_approved,
            "validation_report": str(validation_path.relative_to(ROOT)),
            "technical_accuracy_status": validation.get("technical_accuracy"),
            "duplicate_status": validation.get("duplicates"),
        })
    return findings


def audit_pool(subject):
    if subject in {"python", "java", "dsa"}:
        filenames = {
            "approved": f"{subject}_audited.jsonl",
            "needs_review": f"{subject}_needs_review.jsonl",
            "rejected": f"{subject}_rejected.jsonl",
        }
        counts = Counter()
        ids = {status: set() for status in filenames}
        for status, filename in filenames.items():
            rows = read_jsonl(AUDIT_DIR / filename)
            counts[status] = len(rows)
            ids[status] = {row.get("id") for row in rows if row.get("id")}
        return counts, ids

    if subject in {"c", "cpp"}:
        rows = read_jsonl(AUDIT_DIR / subject / "first_batch_review.jsonl")
        counts = Counter()
        ids = {name: set() for name in STATUS_NAMES}
        for row in rows:
            technical = row.get("technical_correctness")
            status = row.get("audit_status")
            if status == "REJECTED" or technical == "REJECTED":
                group = "rejected"
            elif status == "NEEDS_REVIEW" or technical == "NEEDS_REVIEW":
                group = "needs_review"
            elif status == "APPROVED" and technical in {"PASSED", "APPROVED"}:
                group = "approved"
            else:
                group = "unverified"
            counts[group] += 1
            if row.get("id"):
                ids[group].add(row["id"])
        return counts, ids

    return Counter(), {name: set() for name in STATUS_NAMES}


def classify_raw_records(subject, rows, audit_ids):
    counts = Counter()
    for row in rows:
        record_id = row.get("id")
        if record_id and record_id in audit_ids["approved"]:
            group = "approved"
        elif record_id and record_id in audit_ids["needs_review"]:
            group = "needs_review"
        elif record_id and record_id in audit_ids["rejected"]:
            group = "rejected"
        else:
            group = "unverified"
        counts[group] += 1
    for name in STATUS_NAMES:
        counts.setdefault(name, 0)
    return counts


def make_subject_entry(subject, split_counts):
    raw_path = RAW_DIR / f"{subject}.jsonl"
    rows = read_jsonl(raw_path)
    difficulties = Counter(
        str(row.get("difficulty") or "Unknown")
        for row in rows
    )
    pool_counts, pool_ids = audit_pool(subject)
    raw_status_counts = classify_raw_records(subject, rows, pool_ids)
    sources = subject_sources(subject)
    source_statuses = {source["status"] for source in sources}
    if not source_statuses:
        license_status = "NOT_AUDITED"
    elif source_statuses == {"approved"}:
        license_status = "APPROVED"
    elif "approved" in source_statuses:
        license_status = "MIXED"
    elif "rejected" in source_statuses:
        license_status = "NO_APPROVED_SOURCE"
    else:
        license_status = "UNVERIFIED"

    raw_ids = {row.get("id") for row in rows if row.get("id")}
    extra_approved_ids = pool_ids["approved"] - raw_ids
    subject_splits = split_counts.get(subject, {})
    split_count = sum(subject_splits.values())
    if not rows:
        processing_status = "NO_RAW_RECORDS"
    elif raw_status_counts["unverified"] or raw_status_counts["needs_review"]:
        processing_status = "REVIEW_REQUIRED"
    elif split_count == raw_status_counts["approved"]:
        if any(subject_splits.get(name, 0) == 0 for name in ("train", "validation", "test")):
            processing_status = "APPROVED_RAW_RECORDS_SPLIT_PARTIAL_COVERAGE"
        else:
            processing_status = "APPROVED_RAW_RECORDS_SPLIT"
    else:
        processing_status = "APPROVED_RAW_RECORDS_NOT_FULLY_SPLIT"

    return {
        "subject": subject,
        "raw_file": str(raw_path.relative_to(ROOT)),
        "raw_record_count": len(rows),
        "difficulty_counts": dict(sorted(difficulties.items())),
        "processed_stage_counts": processed_stage_counts(subject),
        "raw_record_status_counts": dict(raw_status_counts),
        "audit_pool_counts": {
            name: pool_counts.get(name, 0)
            for name in STATUS_NAMES
        },
        "approved_audit_records_not_in_raw": len(extra_approved_ids),
        "training_split_counts": dict(sorted(split_counts.get(subject, {}).items())),
        "license_status": license_status,
        "license_evidence": sources,
        "processing_status": processing_status,
    }


def render_checklist(subjects, summary):
    lines = [
        "# PrepZio Dataset Inventory and Checklist",
        "",
        f"- Raw subject JSONL files: {summary['raw_jsonl_file_count']}",
        f"- Raw records: {summary['raw_record_count']}",
        f"- All JSONL records under `raw/` including nested batches: "
        f"{summary['raw_tree_jsonl_record_count']}",
        f"- Raw records matched to approval evidence: {summary['raw_approved_count']}",
        f"- Nested raw batch records not approved for use: "
        f"{summary['nested_raw_batch_inventory']['record_count']}",
        f"- Nested Python batch decisions: "
        f"{summary['nested_raw_batch_inventory']['decision_counts']}",
        f"- Additional Java approved records outside raw: "
        f"{summary['java_additional_reconciliation']['additional_approved_record_count']} "
        f"({summary['java_additional_reconciliation']['consolidation_status_counts']})",
        f"- Archived JSONL records excluded from active datasets: "
        f"{sum(item['record_count'] for item in summary['archived_dataset_inventory'])}",
        f"- Approved records in audit pools but absent from raw files: "
        f"{summary['approved_audit_records_not_in_raw']}",
        "- Empty raw subject files are inventoried as zero records, not as completed datasets.",
        "- License findings reflect the local audit files; they are not a fresh remote license re-check.",
        "",
        "| Subject | Raw | Beginner | Intermediate | Advanced | Approved raw | Review raw | Rejected raw | Approved audit pool | Review pool | Rejected pool | License | Processing |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    for item in subjects:
        difficulty = item["difficulty_counts"]
        raw_status = item["raw_record_status_counts"]
        audit = item["audit_pool_counts"]
        lines.append(
            "| {subject} | {raw} | {beginner} | {intermediate} | {advanced} "
            "| {approved} | {review} | {rejected} | {audit_approved} "
            "| {audit_review} | {audit_rejected} | {license} | {processing} |".format(
                subject=item["subject"],
                raw=item["raw_record_count"],
                beginner=difficulty.get("Beginner", 0),
                intermediate=difficulty.get("Intermediate", 0),
                advanced=difficulty.get("Advanced", 0),
                approved=raw_status["approved"],
                review=raw_status["needs_review"],
                rejected=raw_status["rejected"],
                audit_approved=audit["approved"],
                audit_review=audit["needs_review"],
                audit_rejected=audit["rejected"],
                license=item["license_status"],
                processing=item["processing_status"],
            )
        )
    lines.extend([
        "",
        "## Nested Python batches and report discrepancies",
        "",
        f"The separate `subjects/batches` folder contains "
        f"{summary['nested_raw_batch_inventory']['record_count']} candidate records "
        f"in {summary['nested_raw_batch_inventory']['file_count']} files. "
        f"Only {summary['nested_raw_batch_inventory']['records_with_source_url']} "
        "have a source URL, "
        f"{summary['nested_raw_batch_inventory']['records_with_license']} have a "
        "license field, and "
        f"{summary['nested_raw_batch_inventory']['records_with_audit_status']} "
        "have an audit status. None match the Python audit IDs, so these batches "
        "are not counted as approved or included in training splits. "
        f"Per-record decisions are in "
        f"`{summary['nested_raw_batch_inventory']['review_file']}`.",
        "",
        "## Java records approved outside the top-level raw file",
        "",
        f"{summary['java_additional_reconciliation']['additional_approved_record_count']} "
        "additional Java records match approved audit rows. "
        f"{summary['java_additional_reconciliation']['question_text_matches_cited_source']} "
        "question texts and "
        f"{summary['java_additional_reconciliation']['answer_text_matches_cited_source']} "
        "answers match their cited source files; "
        f"{summary['java_additional_reconciliation']['exact_question_duplicates_with_top_level_raw']} "
        "exact question duplicates were found against top-level Java raw data. "
        f"Near-duplicate pairs at Jaccard >= 0.90: "
        f"{summary['java_additional_reconciliation']['near_duplicate_pairs_with_top_level_raw']} "
        "against raw and "
        f"{summary['java_additional_reconciliation']['near_duplicate_pairs_within_additions']} "
        "within additions. "
        f"Consolidation review: "
        f"{summary['java_additional_reconciliation']['consolidation_status_counts']}. "
        "Existing `APPROVED` audit decisions are preserved.",
        "",
        "| Subject | Final report status | Reported extracted/deduplicated | Legacy report claimed approved/review/rejected | Audit approved/review/rejected | Technical accuracy | Duplicate audit |",
        "|---|---|---:|---:|---:|---|---|",
    ])
    for item in summary["quality_report_reconciliation"]:
        lines.append(
            f"| {item['subject']} | {item['reported_status']} | "
            f"{item['reported_extracted']}/{item['reported_deduplicated']} | "
            f"{item['reported_approved_primary']}/{item['reported_needs_review']}/"
            f"{item['reported_rejected']} | {item['audit_pool_approved']}/"
            f"{item['audit_pool_needs_review']}/{item['audit_pool_rejected']} | "
            f"{item['technical_accuracy_status']} | {item['duplicate_status']} |"
        )
    lines.extend([
        "",
        "Final-report approval totals that differ from the explicit audit pools are "
        "not used to authorize records. Technical accuracy is not fully automated "
        "in these validation reports.",
        "",
        "## Archived datasets (not active Q&A)",
        "",
    ])
    for item in summary["archived_dataset_inventory"]:
        lines.append(
            f"- `{item['file']}`: {item['record_count']} "
            f"{item['record_kind']}; source URL/license/audit fields present: "
            f"{item['has_source_url']}/{item['has_license']}/{item['has_audit_status']}; "
            "excluded from training."
        )
    lines.extend([
        "",
        "## Important reconciliation",
        "",
        "Raw-record approval counts are established by matching raw IDs to audit and validation evidence; raw rows do not carry an `audit_status` field. Audit-pool counts include records in the existing audit files whether or not they are present in the top-level raw subject JSONL. The `approved_audit_records_not_in_raw` field makes this difference explicit.",
        "",
        "## Training splits",
        "",
        f"Current approved raw split counts: {summary['training_split_counts']}. "
        "The existing split manifest is preserved and remains scoped to the 617 approved raw records.",
        "",
        "## Processed text-corpus artifacts (not interview Q&A)",
        "",
        "| Artifact | Chunks | Source license status | Training eligible | Retrieval eligible |",
        "|---|---:|---|---|---|",
    ])
    for artifact in summary["processed_corpus_artifacts"]:
        lines.append(
            f"| `{artifact['file']}` | {artifact['record_count']} | "
            f"{artifact['license_status']} | No | No |"
        )
    lines.extend([
        "",
        "These chunks remain preserved but excluded from training and retrieval. The CC BY DSA book extraction includes an 'except where otherwise noted' clause and has not received a file-level third-party content audit.",
        "",
        "## Role retrieval datasets",
        "",
    ])
    for role, details in summary["role_datasets"].items():
        lines.append(
            f"- `{role}`: {details['records']} records; "
            f"subjects `{details['by_role_subject']}`."
        )
    lines.append("")
    return "\n".join(lines)


def main():
    raw_paths = sorted(RAW_DIR.glob("*.jsonl"))
    if len(raw_paths) != EXPECTED_SUBJECT_COUNT:
        raise ValueError(
            f"Expected {EXPECTED_SUBJECT_COUNT} top-level raw subject JSONL files, "
            f"found {len(raw_paths)}."
        )
    subjects = [path.stem for path in raw_paths]
    split_manifest = read_json(SPLIT_MANIFEST)
    split_counts = {
        split: details.get("subject_counts", {})
        for split, details in split_manifest.get("splits", {}).items()
    }
    per_subject_split_counts = {
        subject: {
            split: counts.get(subject, 0)
            for split, counts in split_counts.items()
        }
        for subject in subjects
    }
    role_manifest = read_json(ROLE_MANIFEST)
    role_datasets = role_manifest.get("role_datasets", {})
    subject_entries = [
        make_subject_entry(subject, per_subject_split_counts)
        for subject in subjects
    ]
    corpus_artifacts = processed_corpus_artifacts()
    batch_inventory = nested_raw_batch_inventory()
    archived_artifacts = archived_dataset_inventory()
    java_additions = java_additional_reconciliation()
    raw_record_count = sum(item["raw_record_count"] for item in subject_entries)
    raw_approved_count = sum(
        item["raw_record_status_counts"]["approved"]
        for item in subject_entries
    )
    approved_not_in_raw = sum(
        item["approved_audit_records_not_in_raw"]
        for item in subject_entries
    )
    overall_audit_counts = {
        name: sum(item["audit_pool_counts"][name] for item in subject_entries)
        for name in STATUS_NAMES
    }
    training_split_totals = {
        split: sum(counts.get(split, 0) for counts in per_subject_split_counts.values())
        for split in split_counts
    }
    summary = {
        "raw_jsonl_file_count": len(raw_paths),
        "raw_record_count": raw_record_count,
        "raw_tree_jsonl_file_count": len(raw_paths) + batch_inventory["file_count"],
        "raw_tree_jsonl_record_count": raw_record_count + batch_inventory["record_count"],
        "raw_approved_count": raw_approved_count,
        "approved_audit_records_not_in_raw": approved_not_in_raw,
        "audit_pool_counts": overall_audit_counts,
        "training_split_counts": training_split_totals,
        "role_datasets": role_datasets,
        "processed_corpus_artifacts": corpus_artifacts,
        "nested_raw_batch_inventory": batch_inventory,
        "archived_dataset_inventory": archived_artifacts,
        "java_additional_reconciliation": java_additions,
        "quality_report_reconciliation": quality_report_reconciliation(subject_entries),
    }
    manifest = {
        "status": "INVENTORIED_WITH_AUDIT_RECONCILIATION",
        "raw_directory": str(RAW_DIR.relative_to(ROOT)),
        "raw_jsonl_file_count": len(raw_paths),
        "raw_record_count": raw_record_count,
        "raw_tree_jsonl_file_count": summary["raw_tree_jsonl_file_count"],
        "raw_tree_jsonl_record_count": summary["raw_tree_jsonl_record_count"],
        "raw_approved_count": raw_approved_count,
        "audit_pool_counts": overall_audit_counts,
        "approved_audit_records_not_in_raw": approved_not_in_raw,
        "approval_method": (
            "Match raw record IDs to subject audit/validation files. C/C++ "
            "records require an approved first-batch review and passing technical review."
        ),
        "license_method": (
            "Summarize existing local source and license audit files; do not infer "
            "permission from a public URL or empty audit."
        ),
        "training_splits": {
            "manifest": str(SPLIT_MANIFEST.relative_to(ROOT)),
            "counts": training_split_totals,
            "scope": "617 approved records present in top-level raw JSONL files",
        },
        "role_datasets": role_datasets,
        "processed_corpus_artifacts": corpus_artifacts,
        "nested_raw_batch_inventory": batch_inventory,
        "archived_dataset_inventory": archived_artifacts,
        "java_additional_reconciliation": java_additions,
        "quality_report_reconciliation": summary["quality_report_reconciliation"],
        "subjects": subject_entries,
    }

    MANIFEST_DIR.mkdir(parents=True, exist_ok=True)
    (MANIFEST_DIR / "dataset_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (MANIFEST_DIR / "dataset_checklist.md").write_text(
        render_checklist(subject_entries, summary),
        encoding="utf-8",
    )
    print(json.dumps({
        "manifest": str((MANIFEST_DIR / "dataset_manifest.json").relative_to(ROOT)),
        "checklist": str((MANIFEST_DIR / "dataset_checklist.md").relative_to(ROOT)),
        "raw_record_count": raw_record_count,
        "raw_approved_count": raw_approved_count,
        "approved_audit_records_not_in_raw": approved_not_in_raw,
        "nested_raw_batch_records": batch_inventory["record_count"],
        "java_additional_approved": java_additions["additional_approved_record_count"],
        "java_additional_consolidation_status_counts": java_additions[
            "consolidation_status_counts"
        ],
        "audit_pool_counts": overall_audit_counts,
    }, indent=2))


if __name__ == "__main__":
    main()
