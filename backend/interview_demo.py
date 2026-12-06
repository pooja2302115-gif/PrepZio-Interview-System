import re
import tempfile
import threading
from collections import Counter
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from backend.model.service import generate_text
from backend.approved_retrieval import (
    ROLE_LABELS,
    ROLE_SUBJECTS,
    SUBJECT_LABELS,
    filter_records,
    load_verified_records,
    rank_records as rank_verified_records,
    source_payload,
)
from backend.resume.parser import extract_resume_text


QUESTION_LIMIT = 5
MAX_RESUME_SIZE = 5 * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}
STOP_WORDS = {
    "about", "after", "also", "and", "are", "because", "been", "being",
    "between", "both", "can", "could", "does", "during", "each", "from",
    "have", "into", "its", "more", "most", "only", "other", "over", "such",
    "than", "that", "their", "them", "then", "there", "these", "they",
    "this", "those", "through", "under", "used", "using", "very", "what",
    "when", "where", "which", "while", "with", "would", "your",
}
CONTRADICTORY_TERMS = (
    ("mutable", "immutable"),
    ("ordered", "unordered"),
    ("synchronous", "asynchronous"),
    ("case-sensitive", "case-insensitive"),
    ("platform-independent", "platform-dependent"),
)
GENERAL_QUESTIONS = (
    {
        "template": "Tell me about yourself and why you are interested in the {role}{company}.",
        "rubric": (
            {"point": "Relevant background", "weight": 3, "cues": ("experience", "background", "education", "career", "worked", "studied")},
            {"point": "Connection to the role or company", "weight": 3, "cues": ("role", "company", "team", "product", "interested", "motivated")},
            {"point": "Specific example or impact", "weight": 4, "cues": ("project", "built", "delivered", "improved", "led", "achieved", "result")},
        ),
    },
    {
        "template": "Tell me about a project you are proud of and the impact you made.",
        "rubric": (
            {"point": "Project goal or context", "weight": 2, "cues": ("project", "goal", "user", "problem", "requirement", "context")},
            {"point": "Your actions or contribution", "weight": 3, "cues": ("designed", "built", "implemented", "led", "owned", "created", "coordinated")},
            {"point": "Result or impact", "weight": 3, "cues": ("reduced", "increased", "delivered", "improved", "users", "performance", "impact", "result")},
            {"point": "Learning or reflection", "weight": 2, "cues": ("learned", "lesson", "changed", "reflection", "next")},
        ),
    },
    {
        "template": "Describe a challenging situation at work or in a project and how you handled it.",
        "rubric": (
            {"point": "Challenge and context", "weight": 2, "cues": ("challenge", "difficult", "problem", "situation", "deadline", "context")},
            {"point": "Actions you took", "weight": 3, "cues": ("investigated", "planned", "communicated", "implemented", "asked", "resolved", "prioritized")},
            {"point": "Outcome", "weight": 3, "cues": ("result", "outcome", "delivered", "resolved", "improved", "completed")},
            {"point": "Lesson learned", "weight": 2, "cues": ("learned", "lesson", "next", "changed", "reflection")},
        ),
    },
    {
        "template": "Tell me about a time you collaborated with someone who had a different perspective.",
        "rubric": (
            {"point": "Team or collaboration context", "weight": 2, "cues": ("team", "colleague", "peer", "collaborated", "partner", "different")},
            {"point": "Communication or disagreement", "weight": 3, "cues": ("discussed", "disagreement", "communicated", "conflict", "aligned", "feedback")},
            {"point": "Your contribution", "weight": 3, "cues": ("proposed", "listened", "facilitated", "supported", "resolved", "compromised")},
            {"point": "Outcome or learning", "weight": 2, "cues": ("resolved", "agreed", "delivered", "learned", "result", "outcome")},
        ),
    },
    {
        "template": "How do you prioritize when you have several competing deadlines?",
        "rubric": (
            {"point": "Prioritization criteria", "weight": 3, "cues": ("impact", "urgency", "deadline", "priority", "risk", "important")},
            {"point": "Plan or trade-offs", "weight": 3, "cues": ("planned", "broke", "scope", "estimate", "sequence", "tradeoff", "trade-off")},
            {"point": "Communication", "weight": 2, "cues": ("communicated", "discussed", "stakeholder", "manager", "team")},
            {"point": "Result or adjustment", "weight": 2, "cues": ("met", "delivered", "completed", "outcome", "adjusted", "reprioritized", "re-prioritized")},
        ),
    },
)
SESSIONS = {}
SESSIONS_LOCK = threading.Lock()

router = APIRouter()


class AnswerRequest(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=100)
    answer_text: str = Field(..., min_length=1, max_length=10000)


class EndRequest(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=100)


def load_records(role_key, subject=None, difficulty=None):
    try:
        records = filter_records(
            load_verified_records(),
            role=role_key,
            subject=subject,
            difficulty=difficulty,
        )
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Approved interview data is unavailable: {exc}",
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return records


def keywords(text):
    return {
        token.lower()
        for token in re.findall(r"[A-Za-z][A-Za-z0-9+#.-]*", text or "")
        if len(token) >= 3 and token.lower() not in STOP_WORDS
    }


def evaluate_answer(record, answer_text):
    reference = re.sub(
        r"```.*?```",
        " ",
        record.get("answer", ""),
        flags=re.S,
    )
    reference = re.sub(r"`([^`]*)`", r"\1", reference)
    points = []
    for line in reference.splitlines():
        line = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s*", "", line)
        line = line.replace("|", " ")
        for sentence in re.split(r"(?<=[.!?])\s+|[;\n]", line):
            sentence = re.sub(r"[#*_>`]", "", sentence).strip(" -:")
            terms = keywords(sentence)
            if len(terms) >= 2:
                points.append({"text": sentence, "terms": terms})

    if not points:
        return {
            "score": 0,
            "correct_points": [],
            "strengths": [],
            "missing_points": [],
            "incorrect_statements": [],
            "feedback": (
                "No scorable reference points were available. The response "
                "was not assigned a correctness score."
            ),
            "evaluation_method": "reference_point_keyword_rubric",
            "rubric": (
                "The approved reference answer is split into content points. "
                "Each point contributes equally to 10; explicit supported "
                "contradictions deduct 2 points each, up to 4. Keyword matches "
                "are evidence only, not semantic correctness verification."
            ),
        }

    answer_terms = keywords(answer_text)
    normalized_reference_terms = keywords(reference)
    answer_sentences = re.split(r"(?<=[.!?])\s+|[\n;]", answer_text)
    incorrect_statements = []
    contradicted_pairs = set()
    for sentence in answer_sentences:
        sentence_terms = keywords(sentence)
        for expected, opposite in CONTRADICTORY_TERMS:
            if (
                expected in normalized_reference_terms
                and opposite not in normalized_reference_terms
                and opposite in sentence_terms
            ) or (
                opposite in normalized_reference_terms
                and expected not in normalized_reference_terms
                and expected in sentence_terms
            ):
                incorrect_statements.append(sentence.strip())
                contradicted_pairs.add((expected, opposite))
                break

    matched_points = []
    missing_points = []
    for point in points:
        overlap = point["terms"] & answer_terms
        threshold = max(1, min(3, (len(point["terms"]) + 2) // 3))
        contradicted = any(
            (expected, opposite) in contradicted_pairs
            and expected in point["terms"]
            and opposite in answer_terms
            or (expected, opposite) in contradicted_pairs
            and opposite in point["terms"]
            and expected in answer_terms
            for expected, opposite in CONTRADICTORY_TERMS
        )
        if len(overlap) >= threshold and not contradicted:
            matched_points.append(point["text"])
        else:
            missing_points.append(point["text"])

    base_score = round(10 * len(matched_points) / len(points))
    penalty = min(4, 2 * len(incorrect_statements))
    score = max(0, base_score - penalty)
    feedback = (
        f"Reference-point rubric: {len(matched_points)} of {len(points)} "
        f"points had sufficient keyword evidence. "
    )
    if incorrect_statements:
        feedback += (
            f"{len(incorrect_statements)} explicit possible contradiction(s) "
            f"were detected; {penalty} point(s) deducted. "
        )
    feedback += (
        "This is a lexical heuristic; it does not determine meaning, "
        "technical correctness, or code execution."
    )
    return {
        "score": score,
        "correct_points": matched_points,
        "strengths": matched_points,
        "missing_points": missing_points,
        "incorrect_statements": incorrect_statements,
        "feedback": feedback,
        "evaluation_method": "reference_point_keyword_rubric",
        "rubric": (
            "The approved reference answer is split into content points. "
            "Each point contributes equally to 10; explicit supported "
            "contradictions deduct 2 points each, up to 4. Keyword matches "
            "are evidence only, not semantic correctness verification."
        ),
    }


def evaluate_general_answer(record, answer_text):
    answer_terms = {
        token.lower()
        for token in re.findall(r"[A-Za-z][A-Za-z0-9+#.-]*", answer_text)
    }
    correct_points = []
    missing_points = []
    score = 0
    for criterion in record["rubric"]:
        if answer_terms.intersection(criterion["cues"]):
            correct_points.append(criterion["point"])
            score += criterion["weight"]
        else:
            missing_points.append(criterion["point"])

    return {
        "score": score,
        "correct_points": correct_points,
        "strengths": correct_points,
        "missing_points": missing_points,
        "incorrect_statements": [],
        "feedback": (
            f"Behavioral rubric evidence was found for {len(correct_points)} "
            f"of {len(record['rubric'])} criteria. This checks for response "
            "structure cues only; it does not judge truth, quality, or meaning."
        ),
        "evaluation_method": "behavioral_rubric_keyword_evidence",
        "rubric": (
            "The question's explicit criteria have weights totaling 10. "
            "A criterion earns its weight when one listed cue appears. "
            "No factual correctness or semantic judgment is made."
        ),
    }


def make_general_question(index, role, company_name):
    template = GENERAL_QUESTIONS[index]
    company = f" at {company_name.strip()}" if company_name.strip() and index == 0 else ""
    return {
        "id": f"general_{index + 1}",
        "question": template["template"].format(role=role, company=company),
        "role_subject": "General",
        "difficulty": "Intermediate",
        "rubric": template["rubric"],
    }


def summarize(session):
    evaluations = session["evaluations"]
    scores = [item["score"] for item in evaluations]
    avg_score = round(sum(scores) / len(scores)) if scores else 0
    strengths = []
    weak_areas = []
    for item in evaluations:
        strengths.extend(item["strengths"])
        weak_areas.extend(item["missing_points"])
    return {
        "overall_score": avg_score * 10,
        "score": avg_score * 10,
        "summary": (
            "Scores are based on lexical overlap with approved reference "
            "answers, not an AI judgment. Review the missing reference points "
            "before treating this as a measure of correctness."
        ),
        "questions": [
            {
                "question_id": item["question_id"],
                "question": item["question"],
                "score": item["score"],
                "feedback": item["feedback"],
                "model_feedback": item.get("model_feedback"),
                "model_feedback_status": item.get("model_feedback_status"),
                "correct_points": item["correct_points"],
                "missing_points": item["missing_points"],
                "incorrect_statements": item["incorrect_statements"],
                "evaluation_method": item["evaluation_method"],
                "source": item.get("source"),
            }
            for item in evaluations
        ],
        "strengths": list(dict.fromkeys(strengths)),
        "weak_areas": list(dict.fromkeys(weak_areas))[:20],
        "suggestions": [
            "Use the question-wise missing reference points to guide review.",
            "Treat rubric scores as feedback only; no semantic model or code execution was used.",
        ],
        "evaluation_method": (
            evaluations[0]["evaluation_method"] if evaluations else "not_evaluated"
        ),
    }


def current_question(session):
    return session["current_question"]


def question_payload(record):
    return {
        "question_id": record.get("id"),
        "question": record.get("question"),
        "subject": SUBJECT_LABELS.get(
            record.get("subject"),
            record.get("role_subject"),
        ),
        "difficulty": record.get("difficulty"),
        "source": {
            "source_id": record.get("source_id"),
            "source_url": record.get("source_url"),
            "source_file": record.get("source_file"),
            "license": record.get("license"),
            "attribution": record.get("attribution"),
        } if record.get("source_url") else None,
    }


def parse_resume_for_query(filename, content):
    extension = Path(filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only PDF, DOCX and TXT resumes are supported.",
        )
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded resume is empty.")
    if len(content) > MAX_RESUME_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Resume file must be 5 MB or smaller.",
        )

    try:
        with tempfile.TemporaryDirectory(prefix="prepzio-interview-") as directory:
            path = Path(directory) / f"resume{extension}"
            path.write_bytes(content)
            return extract_resume_text(str(path))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def coverage_notice(role_key, records):
    counts = Counter(
        SUBJECT_LABELS.get(row.get("subject"), row.get("role_subject"))
        for row in records
    )
    available = ", ".join(
        f"{subject} ({counts[subject]})" for subject in sorted(counts)
    )
    if role_key == "python developer":
        return (
            f"Approved data currently covers: {available}. DBMS has no "
            "approved Python-role Q&A. Questions are selected from approved "
            "records; a custom model does not generate them."
        )
    return (
        f"Approved data currently covers: {available}. Other subjects without "
        "approved role-specific Q&A are not included. Questions are selected "
        "from approved records; a custom model does not generate them."
    )


@router.post("/interview/start")
async def start_interview(
    mode: str = Form("technical"),
    job_role: str = Form(...),
    resume: UploadFile = File(...),
    company_name: str = Form(""),
    subject: str | None = Form(None),
    difficulty: str | None = Form(None),
):
    mode = mode.strip().lower()
    if mode not in {"technical", "general"}:
        raise HTTPException(
            status_code=422,
            detail="Supported interview modes are technical and general.",
        )

    role_label = " ".join(job_role.split())
    if not role_label:
        raise HTTPException(status_code=422, detail="A job role is required.")
    role_key = " ".join(role_label.lower().split())
    if mode == "technical" and role_key not in ROLE_SUBJECTS:
        raise HTTPException(
            status_code=422,
            detail=(
                "Supported roles are Python Developer, Java Developer, C Developer, "
                "C++ Developer, DSA Developer, and Full Stack Developer."
            ),
        )
    if not resume.filename:
        raise HTTPException(status_code=400, detail="A resume filename is required.")

    try:
        content = await resume.read(MAX_RESUME_SIZE + 1)
    finally:
        await resume.close()

    resume_text = parse_resume_for_query(resume.filename, content)
    session_id = str(uuid4())
    if mode == "technical":
        records = load_records(role_key, subject=subject, difficulty=difficulty)
        if not records:
            if not ROLE_SUBJECTS[role_key]:
                raise HTTPException(
                    status_code=503,
                    detail=(
                        "No approved Full-Stack, HTML, CSS, JavaScript, or React "
                        "Q&A exists in the verified 949-record dataset. "
                        "Unverified corpus chunks and unrelated subject records "
                        "are not used."
                    ),
                )
            raise HTTPException(
                status_code=503,
                detail=(
                    f"No approved Q&A context is available for "
                    f"{ROLE_LABELS[role_key]} with the selected filters."
                ),
            )
        role_label = ROLE_LABELS[role_key]
        role_subjects = ROLE_SUBJECTS[role_key]
        preferred_subject = (
            records[0]["subject"] if subject else role_subjects[0]
        )
        preferred_records = [
            row for row in records
            if row.get("subject") == preferred_subject
        ]
        if not preferred_records:
            preferred_records = records
        first = rank_verified_records(
            preferred_records,
            f"{role_label} {subject or ''} {resume_text}",
            set(),
        ) or min(preferred_records, key=lambda row: row["id"])
        notice = coverage_notice(role_key, records)
        total_questions = min(QUESTION_LIMIT, len(records))
    else:
        records = []
        first = make_general_question(0, role_label, company_name)
        notice = (
            "General interview mode uses a fixed behavioral-question rubric. "
            "It does not evaluate factual correctness or use technical reference answers."
        )
        total_questions = len(GENERAL_QUESTIONS)

    session = {
        "mode": mode,
        "role": role_label,
        "company_name": company_name.strip(),
        "records": records,
        "seen_ids": {first.get("id")} if mode == "technical" else set(),
        "current_question": first,
        "question_index": 0,
        "evaluations": [],
        "resume_context_used": bool(resume_text.strip()),
    }
    with SESSIONS_LOCK:
        SESSIONS[session_id] = session

    payload = question_payload(first)
    return {
        "session_id": session_id,
        "question": payload["question"],
        "first_question": payload["question"],
        "question_number": 1,
        "total_questions": total_questions,
        "question_details": payload,
        "coverage_notice": notice,
        "mode": mode,
        "resume_context_used": session["resume_context_used"],
        "question_generation": (
            "approved_data_retrieval"
            if mode == "technical" else "fixed_behavioral_prompts"
        ),
        "model_used": False,
    }


@router.post("/interview/answer")
async def submit_answer(request: AnswerRequest):
    answer = request.answer_text.strip()
    if not answer:
        raise HTTPException(status_code=422, detail="Answer text cannot be blank.")
    with SESSIONS_LOCK:
        session = SESSIONS.get(request.session_id)
        if session is None:
            raise HTTPException(status_code=404, detail="Interview session not found.")

        record = current_question(session)
        if session["mode"] == "general":
            evaluation = evaluate_general_answer(record, answer)
        else:
            evaluation = evaluate_answer(record, answer)
        evaluation.update({
            "question_id": record.get("id"),
            "question": record.get("question"),
        })
        model_prompt = (
            "[SYSTEM]\n"
            "Give one concise, constructive evaluation note grounded only in "
            "the reference answer and evidence list. Do not change the supplied "
            "score or invent technical claims.\n"
            "[USER]\n"
            f"Question: {str(record.get('question', ''))[:220]}\n"
            f"Candidate answer: {answer[:450]}\n"
            f"Reference answer: {str(record.get('answer', ''))[:450]}\n"
            f"Score: {evaluation['score']}/10\n"
            f"Missing points: {'; '.join(evaluation['missing_points'])[:300]}\n"
            "[ASSISTANT]\n"
        )
        try:
            model_feedback = generate_text(model_prompt, max_new_tokens=40)
        except FileNotFoundError as exc:
            evaluation["model_feedback_status"] = "local_model_unavailable"
            evaluation["model_feedback_error"] = str(exc)
        else:
            if not model_feedback:
                raise HTTPException(
                    status_code=503,
                    detail="Local PrepZio model returned empty interview feedback.",
                )
            evaluation["model_feedback"] = model_feedback
            evaluation["model_feedback_status"] = "experimental_local_model"
        if record.get("source_url"):
            evaluation["source"] = source_payload(record)
        session["evaluations"].append(evaluation)
        completed_count = len(session["evaluations"])

        feedback = {
            **evaluation,
            "missing_points": evaluation["missing_points"],
        }
        question_limit = (
            len(GENERAL_QUESTIONS)
            if session["mode"] == "general" else QUESTION_LIMIT
        )
        if completed_count >= question_limit:
            results = summarize(session)
            del SESSIONS[request.session_id]
            return {
                "is_complete": True,
                "completed": True,
                "feedback": feedback,
                "evaluation": feedback,
                "results": results,
            }

        if session["mode"] == "general":
            next_index = session["question_index"] + 1
            next_record = make_general_question(
                next_index,
                session["role"],
                session["company_name"],
            )
        else:
            next_record = rank_verified_records(
                session["records"],
                answer,
                session["seen_ids"],
            )
            if next_record is None:
                next_record = min(
                    (
                        row for row in session["records"]
                        if row.get("id") not in session["seen_ids"]
                    ),
                    key=lambda row: row["id"],
                    default=None,
                )
        if next_record is None:
            results = summarize(session)
            del SESSIONS[request.session_id]
            return {
                "is_complete": True,
                "completed": True,
                "feedback": feedback,
                "evaluation": feedback,
                "results": results,
            }

        if session["mode"] == "general":
            session["question_index"] += 1
        else:
            session["seen_ids"].add(next_record.get("id"))
        session["current_question"] = next_record
        next_payload = question_payload(next_record)
        return {
            "is_complete": False,
            "completed": False,
            "feedback": feedback,
            "evaluation": feedback,
            "question": next_payload["question"],
            "next_question": next_payload["question"],
            "question_number": completed_count + 1,
            "question_details": next_payload,
        }


@router.post("/interview/end")
async def end_interview(request: EndRequest):
    with SESSIONS_LOCK:
        session = SESSIONS.pop(request.session_id, None)
    if session is None:
        raise HTTPException(status_code=404, detail="Interview session not found.")
    return {
        "completed": True,
        "results": summarize(session),
    }
