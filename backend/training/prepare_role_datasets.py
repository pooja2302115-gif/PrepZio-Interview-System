import json
import re
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
AUDIT_DIR = ROOT / "backend" / "data" / "audit"
OUTPUT_DIR = ROOT / "backend" / "data" / "training"
FULLSTACK_CORPUS = (
    ROOT / "backend" / "data" / "processed" / "subjects"
    / "prepzio_fullstack_corpus.jsonl"
)

ROLE_FILES = {
    "python_developer": "python_developer.jsonl",
    "java_developer": "java_developer.jsonl",
    "full_stack_developer": "full_stack_developer.jsonl",
}


def read_jsonl(path):
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def approved_rows(subject):
    rows = read_jsonl(AUDIT_DIR / f"{subject}_audited.jsonl")
    return [
        row for row in rows
        if row.get("audit_status") == "APPROVED"
        and row.get("validation_status") == "APPROVED"
        and row.get("source_url")
        and row.get("license")
        and row.get("attribution")
    ]


def has_fenced_language(answer, language):
    return any(
        fence.strip().lower().split(maxsplit=1)[0] == language
        for fence in re.findall(r"```([^\n`]*)", answer)
        if fence.strip()
    )


def assign_role_subject(row, role):
    source_subject = row["subject"].lower()
    topic = (row.get("topic") or "").lower()

    if source_subject == "dsa":
        return "DSA"
    if source_subject == "python":
        if re.search(
            r"polymorphism|abstraction|inheritance|encapsulation|class",
            row.get("question", ""),
            re.IGNORECASE,
        ):
            return "OOPS"
        return "Python"
    if source_subject != "java":
        return None

    if topic.startswith("02 oops concepts"):
        return "OOPS"
    if topic.startswith("69 sql interview queries"):
        return "DBMS"
    if topic.startswith("14 jdbc basics"):
        return "Backend" if role == "full_stack_developer" else "DBMS"
    if role == "full_stack_developer" and topic.startswith(
        (
            "76 rest api http basics",
            "77 spring boot interview questions",
            "78 hibernate jpa basics",
            "79 microservices basics",
        )
    ):
        return "Backend"
    if source_subject == "java":
        return "Java"
    return None


def role_record(row, role):
    return {
        **row,
        "role": role,
        "role_subject": assign_role_subject(row, role),
        "source_subject": row["subject"],
    }


def prepare_role_rows():
    python_rows = approved_rows("python")
    java_rows = approved_rows("java")
    dsa_rows = approved_rows("dsa")

    python_role = [role_record(row, "python_developer") for row in python_rows]
    python_role.extend(
        role_record(row, "python_developer")
        for row in dsa_rows
        if row.get("source_id") == "complete_dsa_python"
    )

    java_role = [
        role_record(row, "java_developer")
        for row in java_rows
    ]
    java_role.extend(
        role_record(row, "java_developer")
        for row in dsa_rows
        if has_fenced_language(row.get("answer", ""), "java")
    )

    full_stack_role = [
        role_record(row, "full_stack_developer")
        for row in java_rows
        if assign_role_subject(row, "full_stack_developer")
        in {"Backend", "DBMS"}
    ]
    for row in full_stack_role:
        if row["role_subject"] == "DBMS":
            row["role_subject"] = "DBMS"

    return {
        "python_developer": python_role,
        "java_developer": java_role,
        "full_stack_developer": full_stack_role,
    }


def build_fullstack_knowledge_index():
    rows = read_jsonl(FULLSTACK_CORPUS)
    index = []
    for row in rows:
        source = row.get("source", "")
        is_apress_book = source == "The-Full-Stack-Developer.pdf"
        index.append({
            "id": row.get("id"),
            "source_file": source,
            "source_page": row.get("source_page"),
            "chunk_number": row.get("chunk_number"),
            "source_license_status": (
                "PROHIBITED" if is_apress_book else "LICENSE_UNVERIFIED"
            ),
            "retrieval_eligible": False,
            "content_stored": False,
            "audit_note": (
                "Copyright page states all rights are reserved; exclude unless "
                "written permission covers this use."
                if is_apress_book else
                "No completed source or license audit was found."
            ),
        })
    return index


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    role_rows = prepare_role_rows()
    manifest = {
        "status": "PREPARED_FROM_AUDIT_APPROVED_RECORDS",
        "role_datasets": {},
        "excluded_subjects_without_approved_qa": [
            "DBMS for Python",
            "HTML",
            "CSS",
            "JavaScript",
            "React",
        ],
        "fullstack_corpus": {
            "source_chunks": 0,
            "indexed_metadata_records": 0,
            "retrieval_eligible_records": 0,
            "pending_question_candidates": 0,
            "note": (
                "Corpus text is not copied into the index or used for retrieval "
                "because one source is explicitly all-rights-reserved and the "
                "other has no verified license."
            ),
        },
    }

    for role, rows in role_rows.items():
        path = OUTPUT_DIR / ROLE_FILES[role]
        with path.open("w", encoding="utf-8") as file:
            for row in rows:
                file.write(json.dumps(row, ensure_ascii=False) + "\n")

        by_subject = Counter(row["role_subject"] for row in rows)
        by_difficulty = Counter(row.get("difficulty", "Unknown") for row in rows)
        normalized_questions = [
            re.sub(r"\W+", " ", row["question"].lower()).strip()
            for row in rows
        ]
        manifest["role_datasets"][role] = {
            "file": str(path.relative_to(ROOT)),
            "records": len(rows),
            "by_role_subject": dict(sorted(by_subject.items())),
            "by_difficulty": dict(sorted(by_difficulty.items())),
            "duplicate_question_records": (
                len(normalized_questions) - len(set(normalized_questions))
            ),
        }

    knowledge_index = build_fullstack_knowledge_index()
    index_path = OUTPUT_DIR / "full_stack_knowledge_index.jsonl"
    with index_path.open("w", encoding="utf-8") as file:
        for row in knowledge_index:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
    (OUTPUT_DIR / "full_stack_question_candidates.jsonl").write_text(
        "", encoding="utf-8"
    )
    manifest["fullstack_corpus"].update({
        "source_chunks": len(knowledge_index),
        "indexed_metadata_records": len(knowledge_index),
        "retrieval_eligible_records": sum(
            row["retrieval_eligible"] for row in knowledge_index
        ),
        "source_statuses": dict(sorted(Counter(
            row["source_license_status"] for row in knowledge_index
        ).items())),
        "knowledge_index": str(index_path.relative_to(ROOT)),
        "question_candidates": (
            "backend/data/training/full_stack_question_candidates.jsonl"
        ),
    })

    manifest_path = OUTPUT_DIR / "role_dataset_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(manifest, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
