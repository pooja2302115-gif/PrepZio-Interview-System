import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VERIFIED_DATASET = ROOT / "backend" / "data" / "processed" / "verified_qa" / "all.jsonl"

ROLE_SUBJECTS = {
    "python developer": ("python", "dsa"),
    "java developer": ("java", "dsa"),
    "c developer": ("c", "dsa"),
    "c++ developer": ("cpp", "dsa"),
    "dsa developer": ("dsa",),
    "full stack developer": (),
}
ROLE_LABELS = {
    "python developer": "Python Developer",
    "java developer": "Java Developer",
    "c developer": "C Developer",
    "c++ developer": "C++ Developer",
    "dsa developer": "DSA Developer",
    "full stack developer": "Full Stack Developer",
}
SUBJECT_LABELS = {
    "python": "Python",
    "java": "Java",
    "c": "C",
    "cpp": "C++",
    "dsa": "DSA",
}
DIFFICULTIES = {"beginner", "intermediate", "advanced"}
STOP_WORDS = {
    "about", "after", "also", "and", "are", "because", "been", "being",
    "between", "both", "can", "could", "does", "during", "each", "from",
    "have", "into", "its", "more", "most", "only", "other", "over", "such",
    "than", "that", "their", "them", "then", "there", "these", "they",
    "this", "those", "through", "under", "used", "using", "very", "what",
    "when", "where", "which", "while", "with", "would", "your",
}


def normalize_role(role):
    normalized = " ".join((role or "").lower().split())
    if normalized not in ROLE_SUBJECTS:
        raise ValueError(
            "Supported roles are Python Developer, Java Developer, C Developer, "
            "C++ Developer, DSA Developer, and Full Stack Developer."
        )
    return normalized


def normalize_subject(subject):
    normalized = " ".join((subject or "").strip().lower().split())
    aliases = {
        "c++": "cpp",
        "c plus plus": "cpp",
        "data structures and algorithms": "dsa",
        "data structures & algorithms": "dsa",
    }
    normalized = aliases.get(normalized, normalized)
    if normalized not in SUBJECT_LABELS:
        raise ValueError("Supported subjects are Python, Java, C, C++, and DSA.")
    return normalized


def normalize_difficulty(difficulty):
    normalized = (difficulty or "").strip().lower()
    if normalized and normalized not in DIFFICULTIES:
        raise ValueError("Difficulty must be Beginner, Intermediate, or Advanced.")
    return normalized.title() if normalized else None


def load_verified_records():
    if not VERIFIED_DATASET.is_file():
        raise FileNotFoundError(
            f"Verified Q&A dataset is missing: {VERIFIED_DATASET}"
        )
    records = []
    with VERIFIED_DATASET.open(encoding="utf-8") as file:
        for line_number, line in enumerate(file, 1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"{VERIFIED_DATASET}:{line_number}: invalid JSON"
                ) from exc
            if (
                not isinstance(record, dict)
                or record.get("audit_status") != "APPROVED"
                or record.get("validation_status") != "APPROVED"
                or not record.get("question", "").strip()
                or not record.get("answer", "").strip()
                or not all(
                    record.get(field)
                    for field in ("source_url", "source_file", "license", "attribution")
                )
            ):
                continue
            try:
                record["subject"] = normalize_subject(record.get("subject", ""))
                record["difficulty"] = normalize_difficulty(
                    record.get("difficulty", "")
                )
            except ValueError:
                continue
            records.append(record)
    return records


def filter_records(records, role=None, subject=None, difficulty=None):
    role_key = normalize_role(role) if role else None
    subject_key = normalize_subject(subject) if subject else None
    difficulty_value = normalize_difficulty(difficulty)
    allowed_subjects = set(ROLE_SUBJECTS[role_key]) if role_key else None

    return [
        row
        for row in records
        if (allowed_subjects is None or row["subject"] in allowed_subjects)
        and (subject_key is None or row["subject"] == subject_key)
        and (
            difficulty_value is None
            or row["difficulty"] == difficulty_value
        )
    ]


def keywords(text):
    return {
        token.lower()
        for token in re.findall(r"[A-Za-z][A-Za-z0-9+#.-]*", text or "")
        if len(token) >= 2 and token.lower() not in STOP_WORDS
    }


def normalize_query_text(text):
    return re.sub(r"[^a-z0-9+#]+", " ", (text or "").lower()).strip()


def rank_records(records, query, excluded_ids=None):
    excluded = excluded_ids or set()
    query_terms = keywords(query)
    if not query_terms:
        return None
    normalized_query = normalize_query_text(query)

    candidates = []
    for row in records:
        if row.get("id") in excluded:
            continue
        normalized_question = normalize_query_text(row.get("question", ""))
        exact_question = normalized_question == normalized_query
        question_phrase_match = bool(
            normalized_question
            and (
                normalized_question in normalized_query
                or normalized_query in normalized_question
            )
        )
        question_terms = keywords(
            f"{row.get('question', '')} {row.get('topic', '') or ''}"
        )
        answer_terms = keywords(row.get("answer", ""))
        question_overlap = len(query_terms & question_terms)
        answer_overlap = len(query_terms & answer_terms)
        candidates.append((
            exact_question,
            question_phrase_match,
            question_overlap,
            answer_overlap,
            row.get("id", ""),
            row,
        ))

    if not candidates:
        return None
    best = min(
        candidates,
        key=lambda item: (
            not item[0],
            not item[1],
            -item[2],
            -item[3],
            item[4],
        ),
    )
    minimum_question_overlap = min(2, len(query_terms))
    return (
        best[5]
        if best[0] or best[1] or best[2] >= minimum_question_overlap
        else None
    )


def source_payload(record):
    return {
        "id": record.get("id"),
        "subject": SUBJECT_LABELS.get(record.get("subject"), record.get("subject")),
        "topic": record.get("topic"),
        "difficulty": record.get("difficulty"),
        "source_id": record.get("source_id"),
        "source_url": record.get("source_url"),
        "source_file": record.get("source_file"),
        "license": record.get("license"),
        "attribution": record.get("attribution"),
    }


def available_subject_counts(records):
    counts = {}
    for row in records:
        label = SUBJECT_LABELS.get(row["subject"], row["subject"])
        counts[label] = counts.get(label, 0) + 1
    return dict(sorted(counts.items()))
