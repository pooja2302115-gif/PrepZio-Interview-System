import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app import app
from backend.interview_demo import evaluate_answer


class InterviewDemoApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        patcher = patch(
            "backend.interview_demo.generate_text",
            return_value="Your response is clear; consider adding the missing details.",
        )
        self.generate_text = patcher.start()
        self.addCleanup(patcher.stop)

    def start(self, role="Python Developer", subject=None, difficulty=None):
        data = {
            "mode": "technical",
            "job_role": role,
            "company_name": "",
        }
        if subject:
            data["subject"] = subject
        if difficulty:
            data["difficulty"] = difficulty
        response = self.client.post(
            "/api/v1/interview/start",
            data=data,
            files={"resume": ("resume.txt", b"Python developer with API experience", "text/plain")},
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_interview_answers_complete_with_ui_compatible_summary(self):
        started = self.start()
        self.assertTrue(started["session_id"])
        self.assertTrue(started["question"])
        self.assertIn("coverage_notice", started)
        self.assertEqual(
            started["question_generation"],
            "approved_data_retrieval",
        )
        self.assertFalse(started["model_used"])
        self.assertEqual(started["question_details"]["subject"], "Python")
        self.assertTrue(started["question_details"]["source"]["source_file"])

        for index in range(started["total_questions"]):
            response = self.client.post(
                "/api/v1/interview/answer",
                json={
                    "session_id": started["session_id"],
                    "answer_text": "Python is interpreted and dynamically typed.",
                },
            )
            self.assertEqual(response.status_code, 200, response.text)
            result = response.json()
            self.assertIn("feedback", result)
            self.assertIn("score", result["feedback"])
            self.assertEqual(
                result["feedback"]["model_feedback_status"],
                "experimental_local_model",
            )
            self.assertTrue(result["feedback"]["model_feedback"])
            if index < started["total_questions"] - 1:
                self.assertFalse(result["is_complete"])
                self.assertTrue(result["next_question"])
                self.assertTrue(result["question_details"]["source"]["source_url"])
            else:
                self.assertTrue(result["is_complete"])
                self.assertIn("overall_score", result["results"])
                self.assertIn("questions", result["results"])
                self.assertTrue(result["results"]["questions"][0]["source"]["source_file"])

    def test_full_stack_discloses_no_verified_role_specific_q_and_a(self):
        response = self.client.post(
            "/api/v1/interview/start",
            data={"mode": "technical", "job_role": "Full Stack Developer"},
            files={"resume": ("resume.txt", b"Full-stack developer", "text/plain")},
        )
        self.assertEqual(response.status_code, 503)
        self.assertIn("No approved Full-Stack", response.json()["detail"])
        self.assertIn("Unverified corpus chunks", response.json()["detail"])

    def test_java_role_starts_with_source_provenance(self):
        started = self.start("Java Developer")
        self.assertTrue(started["question"])
        self.assertEqual(started["question_details"]["subject"], "Java")
        self.assertTrue(started["question_details"]["source"]["source_url"])
        self.assertTrue(started["question_details"]["source"]["license"])
        self.assertTrue(started["question_details"]["source"]["source_file"])
        ended = self.client.post(
            "/api/v1/interview/end",
            json={"session_id": started["session_id"]},
        )
        self.assertEqual(ended.status_code, 200, ended.text)

    def test_c_cpp_and_dsa_roles_use_approved_subject_records(self):
        for role, expected_subject in (
            ("C Developer", "C"),
            ("C++ Developer", "C++"),
            ("DSA Developer", "DSA"),
        ):
            with self.subTest(role=role):
                started = self.start(role)
                self.assertEqual(
                    started["question_details"]["subject"],
                    expected_subject,
                )
                self.assertTrue(started["question_details"]["source"]["source_file"])
                response = self.client.post(
                    "/api/v1/interview/answer",
                    json={
                        "session_id": started["session_id"],
                        "answer_text": "The answer includes relevant technical details.",
                    },
                )
                self.assertEqual(response.status_code, 200, response.text)
                self.assertIn("source", response.json()["feedback"])
                self.assertEqual(
                    response.json()["feedback"]["source"]["subject"],
                    expected_subject,
                )

    def test_interview_subject_and_difficulty_filters(self):
        started = self.start(
            "Java Developer",
            subject="DSA",
            difficulty="Intermediate",
        )
        self.assertEqual(started["question_details"]["subject"], "DSA")
        self.assertEqual(started["question_details"]["difficulty"], "Intermediate")
        self.assertTrue(started["question_details"]["source"]["source_url"])

    def test_rejects_unsupported_roles(self):
        response = self.client.post(
            "/api/v1/interview/start",
            data={"mode": "technical", "job_role": "Ruby Developer"},
            files={"resume": ("resume.txt", b"some resume text", "text/plain")},
        )
        self.assertEqual(response.status_code, 422)

    def test_general_mode_starts_scores_next_question_and_ends(self):
        response = self.client.post(
            "/api/v1/interview/start",
            data={
                "mode": "general",
                "job_role": "Software Developer",
                "company_name": "Example Co",
            },
            files={
                "resume": (
                    "resume.txt",
                    b"Software developer with project experience",
                    "text/plain",
                )
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        started = response.json()
        self.assertIn("Example Co", started["question"])
        self.assertIn("behavioral-question rubric", started["coverage_notice"])
        self.assertEqual(
            started["question_generation"],
            "fixed_behavioral_prompts",
        )

        answer = self.client.post(
            "/api/v1/interview/answer",
            json={
                "session_id": started["session_id"],
                "answer_text": (
                    "My experience includes the role. I built a project, "
                    "delivered it, and I am interested in the company."
                ),
            },
        )
        self.assertEqual(answer.status_code, 200, answer.text)
        result = answer.json()
        self.assertEqual(
            result["feedback"]["evaluation_method"],
            "behavioral_rubric_keyword_evidence",
        )
        self.assertEqual(result["feedback"]["score"], 10)
        self.assertTrue(result["next_question"])
        self.assertFalse(result["is_complete"])

        ended = self.client.post(
            "/api/v1/interview/end",
            json={"session_id": started["session_id"]},
        )
        self.assertEqual(ended.status_code, 200, ended.text)
        self.assertEqual(len(ended.json()["results"]["questions"]), 1)

    def test_reference_evaluator_reports_points_and_explicit_contradiction(self):
        record = {"answer": "A Python list is mutable and ordered."}
        correct = evaluate_answer(
            record,
            "A Python list is mutable and ordered.",
        )
        self.assertEqual(correct["score"], 10)
        self.assertTrue(correct["correct_points"])
        self.assertFalse(correct["incorrect_statements"])

        incorrect = evaluate_answer(
            record,
            "A Python list is immutable and ordered.",
        )
        self.assertEqual(incorrect["score"], 0)
        self.assertFalse(incorrect["correct_points"])
        self.assertEqual(len(incorrect["incorrect_statements"]), 1)
        self.assertTrue(incorrect["missing_points"])


if __name__ == "__main__":
    unittest.main()
