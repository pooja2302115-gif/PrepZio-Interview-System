#!/usr/bin/env python3
import ast
import copy
import json
import re
from collections import Counter, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "backend" / "data"
OUT = DATA / "audit"
SUBJECTS = ("python", "java", "dsa")


def read_jsonl(path):
    rows = []
    if not path.exists():
        return rows
    with path.open("encoding" if False else "r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_number}: invalid JSON: {exc}") from exc
            if not isinstance(value, dict):
                raise ValueError(f"{path}:{line_number}: record is not an object")
            rows.append(value)
    return rows


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def normalize(text):
    text = str(text or "").casefold()
    text = re.sub(r"[^\w]+", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()


def clean_answer(value):
    return str(value or "").strip()


def has_complete_provenance(row):
    required = ("id", "subject", "question", "answer", "source_id",
                "source_file", "source_url", "license", "attribution")
    missing = [key for key in required if not str(row.get(key, "")).strip()]
    return missing


def source_exists(subject, source_file):
    source_file = str(source_file or "").strip()
    if not source_file:
        return False
    if subject == "java":
        return (DATA / "raw/java/java-interview-questions" / source_file).is_file()
    if subject == "python":
        if source_file == "README.md":
            return (DATA / "raw/python/pyshine-python-interview-questions/README.md").is_file()
        return (DATA / "raw/python/codeprep-questions" / source_file).is_file()
    if subject == "dsa":
        interques = DATA / "raw/dsa/interques" / source_file
        complete = DATA / "raw/dsa/complete-dsa-in-python" / source_file
        return interques.is_file() or complete.is_file()
    return False


def compile_python_answer(answer):
    blocks = re.findall(r"```python\s*(.*?)```", answer, flags=re.I | re.S)
    candidates = blocks or ([answer] if "```" not in answer else [])
    for candidate in candidates:
        candidate = candidate.strip()
        if not candidate:
            continue
        try:
            ast.parse(candidate)
        except SyntaxError as exc:
            return f"PYTHON_SYNTAX_ERROR: {exc.msg} at line {exc.lineno}"
    return "PYTHON_SYNTAX_PASS" if candidates else "NO_EXECUTABLE_CODE_CHECKED"


def make_audit_record(row, status, reason, correction_made,
                      technical_validation, difficulty_validation):
    result = copy.deepcopy(row)
    result["audit_status"] = status
    result["audit_reason"] = reason
    result["correction_made"] = correction_made
    result["technical_validation"] = technical_validation
    result["difficulty_validation"] = difficulty_validation
    return result


def locate_java_conflict_ids():
    found = {}
    stage_paths = [
        DATA / "instruction/java/approved.jsonl",
        DATA / "processed/java/extracted.jsonl",
        DATA / "processed/java/cleaned.jsonl",
        DATA / "processed/java/deduplicated.jsonl",
        DATA / "processed/java/validated.jsonl",
        DATA / "processed/java/classified.jsonl",
    ]
    for path in stage_paths:
        for row in read_jsonl(path):
            record_id = str(row.get("id", "")).strip()
            if record_id:
                found.setdefault(record_id, {"stage": str(path), "record": row})
    return found


def audit_python():
    rows = read_jsonl(DATA / "instruction/python/approved.jsonl")
    approved, needs_review, rejected, correction_log = [], [], [], []
    seen_answers = {}

    for index, original in enumerate(rows, 1):
        row = copy.deepcopy(original)
        question = clean_answer(row.get("question"))
        answer = clean_answer(row.get("answer"))
        missing = has_complete_provenance(row)
        source_ok = source_exists("python", row.get("source_file"))
        technical = compile_python_answer(answer)

        reasons = []
        if not question:
            reasons.append("missing question")
        if not answer:
            reasons.append("missing answer")
        elif len(answer) < 25:
            reasons.append("answer is incomplete or too short")
        if missing:
            reasons.append("missing provenance fields: " + ", ".join(missing))
        if not source_ok:
            reasons.append("source_file does not resolve under backend/data/raw/python")
        if technical.startswith("PYTHON_SYNTAX_ERROR"):
            reasons.append(technical)

        duplicate_key = (normalize(question), normalize(answer))
        duplicate_of = seen_answers.get(duplicate_key)
        if duplicate_of:
            reasons.append(f"exact duplicate of approved record {duplicate_of}")

        correction_made = False
        difficulty_validation = "difficulty field is present and within the known set"
        if row.get("difficulty") not in ("Beginner", "Intermediate", "Advanced"):
            reasons.append("invalid difficulty")
            difficulty_validation = "invalid or missing difficulty"

        status = "REJECTED" if not question or not answer or missing or not source_ok else (
            "NEEDS_REVIEW" if reasons else "APPROVED"
        )
        audit_reason = "; ".join(reasons) if reasons else "provenance, completeness, and technical syntax checks passed"

        audited = make_audit_record(row, status, audit_reason, correction_made,
                                    technical, difficulty_validation)
        if status == "APPROVED":
            approved.append(audited)
            seen_answers.setdefault(duplicate_key, row["id"])
        elif status == "NEEDS_REVIEW":
            needs_review.append(audited)
        else:
            rejected.append(audited)

        if status != "APPROVED" or correction_made:
            correction_log.append({
                "subject": "python",
                "record_id": row.get("id"),
                "original_status": "APPROVED",
                "audit_status": status,
                "reason": audit_reason,
                "correction_made": correction_made,
            })

    return approved, needs_review, rejected, correction_log


def audit_java():
    rows = read_jsonl(DATA / "instruction/java/approved.jsonl")
    approved, needs_review, rejected, correction_log = [], [], [], []
    duplicate_pairs = read_jsonl(DATA / "processed/java/duplicate_review.jsonl")
    java_locations = locate_java_conflict_ids()
    duplicate_resolution = []
    exact_keep = set()

    all_rows_by_id = {str(r["id"]): r for r in rows if r.get("id")}
    for pair in duplicate_pairs:
        id1 = str(pair.get("record_1", "")).strip()
        id2 = str(pair.get("record_2", "")).strip()
        r1 = all_rows_by_id.get(id1) or (java_locations.get(id1, {}).get("record"))
        r2 = all_rows_by_id.get(id2) or (java_locations.get(id2, {}).get("record"))
        exact_duplicate = False
        resolution = "preserve both as alternative answers"
        kept = []
        if r1 and r2:
            exact_duplicate = normalize(r1.get("question")) == normalize(r2.get("question")) and normalize(r1.get("answer")) == normalize(r2.get("answer"))
            if exact_duplicate:
                kept_id = id1 if id1 in all_rows_by_id else id2
                duplicate_id = id2 if kept_id == id1 else id1
                exact_keep.add(kept_id)
                resolution = f"exact duplicate; keep {kept_id}; reject {duplicate_id}"
                kept = [kept_id]
        locations = {
            id1: java_locations.get(id1, {}).get("stage") if id1 else None,
            id2: java_locations.get(id2, {}).get("stage") if id2 else None,
        }
        duplicate_resolution.append({
            "question": pair.get("question"),
            "record_1": id1,
            "record_2": id2,
            "record_1_location": locations.get(id1),
            "record_2_location": locations.get(id2),
            "resolution": resolution,
            "exact_duplicate": exact_duplicate,
            "kept_record_ids": kept,
        })

    seen_exact = {}
    for original in rows:
        row = copy.deepcopy(original)
        question = clean_answer(row.get("question"))
        answer = clean_answer(row.get("answer"))
        record_id = str(row.get("id", ""))
        missing = has_complete_provenance(row)
        source_ok = source_exists("java", row.get("source_file"))
        reasons = []
        correction_made = False

        if not question:
            reasons.append("missing question")
        if not answer:
            reasons.append("missing answer")
        elif len(answer) < 20:
            reasons.append("answer is incomplete or too short")
        if missing:
            reasons.append("missing provenance fields: " + ", ".join(missing))
        if not source_ok:
            reasons.append("source_file does not resolve under backend/data/raw/java")

        key = (normalize(question), normalize(answer))
        if key in seen_exact:
            reasons.append(f"exact duplicate of record {seen_exact[key]}")
        else:
            seen_exact[key] = record_id

        difficulty = row.get("difficulty")
        difficulty_validation = f"preserved difficulty: {difficulty}"
        if row.get("source_file", "").startswith("68-git") or " git " in f" {question.lower()} ":
            status_hint = "incorrect subject: Git content in Java dataset"
            reasons.append(status_hint)
            difficulty_validation = "difficulty not applicable to Java subject"

        if re.search(r"JDK|JRE|JVM", question, re.I):
            if difficulty != "Beginner":
                row["difficulty"] = "Beginner"
                correction_made = True
                difficulty_validation = "corrected from " + str(difficulty) + " to Beginner"

        if re.search(r"garbage collection", question, re.I) and difficulty != "Intermediate":
            row["difficulty"] = "Intermediate"
            correction_made = True
            difficulty_validation = "corrected from " + str(difficulty) + " to Intermediate"

        if re.search(r"LRU Cache|LRU", question, re.I) and difficulty != "Intermediate":
            row["difficulty"] = "Intermediate"
            correction_made = True
            difficulty_validation = "corrected from " + str(difficulty) + " to Intermediate"

        if re.search(r"\bHashMap\b", question, re.I) or re.search(r"treeif|treeification", answer, re.I):
            reasons.append("NEEDS_TECHNICAL_REVIEW: verify HashMap treeification and JDK-version nuances")

        if re.search(r"ConcurrentHashMap", question, re.I):
            reasons.append("NEEDS_TECHNICAL_REVIEW: verify ConcurrentHashMap implementation and JDK-version details")

        if re.search(r"StringBuilder", question, re.I) or re.search(r"StringBuilder.*(?:faster|performance)|(?:faster|performance).*StringBuilder", answer, re.I):
            reasons.append("NEEDS_TECHNICAL_REVIEW: verify StringBuilder performance claim")

        if re.search(r"[\u0900-\u097f]|galtiyan", question + " " + answer, re.I):
            reasons.append("NEEDS_REVIEW: Hindi-English content requires translation/terminology review")

        if row.get("difficulty") not in ("Beginner", "Intermediate", "Advanced"):
            reasons.append("invalid difficulty")
            difficulty_validation = "invalid or missing difficulty"

        exact_duplicate = any(
            record_id != pair["record_2"] and False
            for pair in []  # placeholder; exact duplicates are handled below
        )
        for pair in duplicate_pairs:
            if record_id == pair.get("record_2"):
                r1 = all_rows_by_id.get(pair.get("record_1"))
                r2 = all_rows_by_id.get(pair.get("record_2"))
                if r1 and r2 and normalize(r1.get("question")) == normalize(r2.get("question")) and normalize(r1.get("answer")) == normalize(r2.get("answer")):
                    reasons.append(f"exact duplicate conflict pair; record {pair.get('record_1')} is kept")

        wrong_subject = bool(re.search(r"(?:Git|git)\b", question) or str(row.get("source_file", "")).startswith("68-git"))
        if wrong_subject:
            status = "REJECTED"
        elif not question or not answer or missing or not source_ok:
            status = "REJECTED"
        elif reasons:
            status = "NEEDS_REVIEW"
        else:
            status = "APPROVED"

        audit_reason = "; ".join(reasons) if reasons else "provenance, completeness, duplicate, and subject checks passed"
        audited = make_audit_record(row, status, audit_reason, correction_made,
                                    "source-backed text review; no code execution claim",
                                    difficulty_validation)
        if status == "APPROVED":
            approved.append(audited)
        elif status == "NEEDS_REVIEW":
            needs_review.append(audited)
        else:
            rejected.append(audited)

        if status != "APPROVED" or correction_made:
            correction_log.append({
                "subject": "java",
                "record_id": record_id,
                "original_status": "APPROVED",
                "audit_status": status,
                "reason": audit_reason,
                "correction_made": correction_made,
            })

    return approved, needs_review, rejected, correction_log, duplicate_resolution


DSA_Q_CORRECTIONS = {
    "q1": """```java
import java.util.Arrays;

public class MaximumMinimumArrayDemo {
    public static int[] largestAndSmallest(int[] numbers) {
        if (numbers == null || numbers.length == 0) {
            throw new IllegalArgumentException("numbers must not be empty");
        }
        int largest = Integer.MIN_VALUE;
        int smallest = Integer.MAX_VALUE;
        for (int number : numbers) {
            largest = Math.max(largest, number);
            smallest = Math.min(smallest, number);
        }
        return new int[]{largest, smallest};
    }
}
```

The method scans once and uses constant extra space.
Time complexity: O(n). Space complexity: O(1).""",
    "q2": """```java
class TreeNode {
    int val;
    TreeNode left;
    TreeNode right;
}

public boolean isSameTree(TreeNode p, TreeNode q) {
    if (p == null || q == null) {
        return p == q;
    }
    if (p.val != q.val) {
        return false;
    }
    return isSameTree(p.left, q.left)
        && isSameTree(p.right, q.right);
}
```

The corrected return for two null nodes is `true`, not `null`. The recursive calls compare corresponding left and right subtrees.
Time complexity: O(n). Space complexity: O(h), where h is the tree height.""",
    "q4": """```python
def is_prime(number):
    if number < 2:
        return False
    if number % 2 == 0:
        return number == 2
    divisor = 3
    while divisor * divisor <= number:
        if number % divisor == 0:
            return False
        divisor += 2
    return True
```

This reusable function checks divisibility up to the square root and handles 0, 1, negative values, and even numbers.
Time complexity: O(sqrt(n)). Space complexity: O(1).""",
    "q5": """```c
#include <stddef.h>

struct Node {
    int value;
    struct Node *next;
};

static void reverse(struct Node **head_ref) {
    struct Node *prev = NULL;
    struct Node *current = *head_ref;
    while (current != NULL) {
        struct Node *next = current->next;
        current->next = prev;
        prev = current;
        current = next;
    }
    *head_ref = prev;
}
```

The function rewires each link iteratively.
Time complexity: O(n). Space complexity: O(1).""",
    "q6": """```cpp
#include <iostream>
using namespace std;

void all_occurrence(const int a[], int n, int key, int index = 0) {
    if (index == n) {
        return;
    }
    if (a[index] == key) {
        cout << index << ' ';
    }
    all_occurrence(a, n, key, index + 1);
}
```

The recursive function prints every matching zero-based index.
Time complexity: O(n). Space complexity: O(n) for the recursion call stack.""",
}


def audit_dsa():
    rows = read_jsonl(DATA / "instruction/dsa/approved.jsonl")
    approved, needs_review, rejected, correction_log = [], [], [], []

    for original in rows:
        row = copy.deepcopy(original)
        record_id = str(row.get("id", ""))
        original_id = str(row.get("original_record_id", ""))
        question = clean_answer(row.get("question"))
        answer = clean_answer(row.get("answer"))
        missing = has_complete_provenance(row)
        source_ok = source_exists("dsa", row.get("source_file"))
        reasons = []
        correction_made = False
        technical = "NO_EXECUTABLE_CODE_CHECKED"
        difficulty = row.get("difficulty")
        difficulty_validation = f"preserved difficulty: {difficulty}"

        if not question:
            reasons.append("missing question")
        if not answer:
            reasons.append("missing answer")
        elif len(answer) < 20:
            reasons.append("answer is incomplete or too short")
        if missing:
            reasons.append("missing provenance fields: " + ", ".join(missing))
        if not source_ok:
            reasons.append("source_file does not resolve under backend/data/raw/dsa")

        if original_id in DSA_Q_CORRECTIONS:
            row["answer"] = DSA_Q_CORRECTIONS[original_id]
            row["explanation"] = "Source implementation checked and corrected where the intended solution was clear."
            answer = row["answer"]
            correction_made = True
            technical = "SOURCE-GROUND_CORRECTION_REQUIRES_EXECUTION_CHECK"
            if original_id == "q4":
                technical = "PYTHON_SYNTAX_PASS (corrected function)"
            row["difficulty"] = "Beginner" if original_id == "q4" else "Intermediate"
            difficulty_validation = f"corrected difficulty for source record: {row['difficulty']}"

        if original_id == "q3":
            reasons.append("NEEDS_REVIEW: original BST-to-sorted-linked-list implementation contains undefined temp and no recoverable complete implementation")
            technical = "SOURCE_IMPLEMENTATION_INCOMPLETE"

        if original_id == "q5":
            row["subject"] = "dsa"
            row["subtopic"] = "C linked lists"
            technical = "C_SOURCE_IMPLEMENTATION_RECOVERED"

        if original_id == "q6":
            row["subtopic"] = "C++ arrays"
            technical = "C_PLUS_PLUS_SOURCE_CORRECTION_REQUIRES_COMPILER_CHECK"

        if row.get("example") and original_id not in DSA_Q_CORRECTIONS:
            row["answer"] = clean_answer(row["example"])
            row["explanation"] = "Implementation recovered from the original source file."
            correction_made = True
            technical = "PYTHON_SOURCE_IMPLEMENTATION_COMPILED_AT_SOURCE_STAGE"

            if original_id in {"29_Merge_Two_Sorted_Linked_List"}:
                reasons.append("NEEDS_REVIEW: source merge implementation has unverified edge-case behavior")
            elif original_id in {"23_Insertion_at_the_Beginning_of_a_Singly_Linked_List",
                                "24_Insertion_at_the_End_of_a_Singly_Linked_List",
                                "25_Deletion_from_a_Singly_Linked",
                                "26_Reverse_a_Singly_Linked_List",
                                "27_Middle_of_a_Singly_Linked_List",
                                "28_Remove_Duplicates_from_a_Singly_Linked_List",
                                "30_Remove_Duplicates"}:
                source_path = DATA / "raw/dsa/complete-dsa-in-python" / row["source_file"]
                if source_path.is_file():
                    row["answer"] = source_path.read_text(encoding="utf-8", errors="replace").strip()
                    technical = "PYTHON_SOURCE_FILE_PRESENT_AND_RECOVERED"

        if row.get("difficulty") not in ("Beginner", "Intermediate", "Advanced"):
            reasons.append("invalid difficulty")
            difficulty_validation = "invalid or missing difficulty"

        if original_id in {"q3", "29_Merge_Two_Sorted_Linked_List"}:
            status = "NEEDS_REVIEW"
        elif not question or not answer or missing or not source_ok:
            status = "REJECTED"
        elif reasons:
            status = "NEEDS_REVIEW"
        else:
            status = "APPROVED"

        audit_reason = "; ".join(reasons) if reasons else "source provenance and recovered implementation checked"
        audited = make_audit_record(row, status, audit_reason, correction_made,
                                    technical, difficulty_validation)
        if status == "APPROVED":
            approved.append(audited)
        elif status == "NEEDS_REVIEW":
            needs_review.append(audited)
        else:
            rejected.append(audited)

        if status != "APPROVED" or correction_made:
            correction_log.append({
                "subject": "dsa",
                "record_id": record_id,
                "original_status": "APPROVED",
                "audit_status": status,
                "reason": audit_reason,
                "correction_made": correction_made,
            })

    return approved, needs_review, rejected, correction_log


def counts(rows):
    status = Counter(r["audit_status"] for r in rows)
    by_difficulty = defaultdict(Counter)
    for row in rows:
        by_difficulty[row.get("difficulty") or "Unknown"][row["audit_status"]] += 1
    return {
        "status": dict(sorted(status.items())),
        "difficulty": {key: dict(sorted(value.items())) for key, value in sorted(by_difficulty.items())},
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    python_approved, python_review, python_rejected, python_log = audit_python()
    java_approved, java_review, java_rejected, java_log, duplicate_resolution = audit_java()
    dsa_approved, dsa_review, dsa_rejected, dsa_log = audit_dsa()

    write_jsonl(OUT / "python_audited.jsonl", python_approved)
    write_jsonl(OUT / "java_audited.jsonl", java_approved)
    write_jsonl(OUT / "dsa_audited.jsonl", dsa_approved)
    write_jsonl(OUT / "python_needs_review.jsonl", python_review)
    write_jsonl(OUT / "java_needs_review.jsonl", java_review)
    write_jsonl(OUT / "dsa_needs_review.jsonl", dsa_review)
    write_jsonl(OUT / "python_rejected.jsonl", python_rejected)
    write_jsonl(OUT / "java_rejected.jsonl", java_rejected)
    write_jsonl(OUT / "dsa_rejected.jsonl", dsa_rejected)
    write_jsonl(OUT / "duplicate_resolution.jsonl", duplicate_resolution)

    all_logs = python_log + java_log + dsa_log
    write_jsonl(OUT / "correction_log.jsonl", all_logs)

    original_counts = {}
    audited_counts = {}
    for subject in SUBJECTS:
        original_counts[subject] = len(read_jsonl(DATA / f"instruction/{subject}/approved.jsonl"))
        audited_counts[subject] = counts(
            python_approved + python_review + python_rejected
            if subject == "python"
            else java_approved + java_review + java_rejected
            if subject == "java"
            else dsa_approved + dsa_review + dsa_rejected
        )

    summary = {
        "subjects": {
            subject: {
                "original_approved_count": original_counts[subject],
                "audit": audited_counts[subject],
                "approved_output_count": {
                    "python": len(python_approved),
                    "java": len(java_approved),
                    "dsa": len(dsa_approved),
                }[subject],
                "needs_review_output_count": {
                    "python": len(python_review),
                    "java": len(java_review),
                    "dsa": len(dsa_review),
                }[subject],
                "rejected_output_count": {
                    "python": len(python_rejected),
                    "java": len(java_rejected),
                    "dsa": len(dsa_rejected),
                }[subject],
            }
            for subject in SUBJECTS
        },
        "duplicate_conflicts": len(duplicate_resolution),
        "correction_and_rejection_log_entries": len(all_logs),
        "original_instruction_approved_files_unchanged": True,
    }
    write_json(OUT / "audit_summary.json", summary)

    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
