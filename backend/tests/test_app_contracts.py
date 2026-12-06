import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import backend.app as app_module
from backend.app import app
from backend.approved_retrieval import load_verified_records


class ApiContractTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        patcher = patch(
            "backend.app.generate_text",
            return_value="Mocked local model response.",
        )
        self.generate_text = patcher.start()
        self.addCleanup(patcher.stop)

    def test_chat_accepts_frontend_session_id_and_uses_grounded_local_model(self):
        record = next(
            row for row in load_verified_records()
            if row["subject"] == "java"
            and "platform-independent" in row["question"].lower()
        )
        response = self.client.post(
            "/api/v1/chat",
            json={
                "message": f"[Technical interview] {record['question']}",
                "session_id": "chat-session-1",
                "subject": "Java",
            },
        )

        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(payload["session_id"], "chat-session-1")
        self.assertEqual(payload["conversation_id"], "chat-session-1")
        self.assertEqual(payload["model_status"], "custom_model_grounded_generation")
        self.assertIn(record["answer"], payload["response"])
        self.assertIn("Mocked local model response.", payload["response"])
        self.assertEqual(payload["source"]["id"], record["id"])
        self.assertEqual(payload["source"]["source_file"], record["source_file"])
        self.assertTrue(payload["source"]["source_url"])
        self.assertTrue(payload["source"]["license"])
        self.assertEqual(payload["model"], "PrepZio-CS-LLM")
        self.generate_text.assert_called_once()
        self.assertNotIn("rejected", payload["response"].lower())

    def test_chat_discloses_when_no_approved_reference_matches(self):
        response = self.client.post(
            "/api/v1/chat",
            json={
                "message": "[HR interview] Help me structure an answer.",
                "session_id": "hr-session",
            },
        )

        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(payload["model_status"], "retrieval_fallback_no_match")
        self.assertIsNone(payload["source"])
        self.assertIn("no approved reference collection", payload["response"])
        self.assertIn("No answer was generated", payload["response"])

    def test_chat_preserves_legacy_conversation_id(self):
        response = self.client.post(
            "/api/v1/chat",
            json={
                "message": "No suitable context for this prompt.",
                "conversation_id": "legacy-conversation",
            },
        )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["session_id"], "legacy-conversation")
        self.assertEqual(
            response.json()["conversation_id"],
            "legacy-conversation",
        )

    def test_chat_retrieves_verified_records_for_every_available_subject(self):
        records = load_verified_records()
        for subject in ("python", "java", "c", "cpp", "dsa"):
            with self.subTest(subject=subject):
                record = next(row for row in records if row["subject"] == subject)
                response = self.client.post(
                    "/api/v1/chat",
                    json={
                        "message": record["question"],
                        "subject": subject,
                        "difficulty": record["difficulty"],
                    },
                )
                self.assertEqual(response.status_code, 200, response.text)
                payload = response.json()
                self.assertEqual(
                    payload["model_status"],
                    "custom_model_grounded_generation",
                )
                expected_label = {
                    "python": "Python",
                    "java": "Java",
                    "c": "C",
                    "cpp": "C++",
                    "dsa": "DSA",
                }[subject]
                self.assertEqual(
                    payload["source"]["subject"],
                    expected_label,
                )
                self.assertEqual(payload["source"]["id"], record["id"])
                self.assertIn(record["answer"], payload["response"])
                self.assertEqual(
                    payload["source"]["difficulty"],
                    record["difficulty"],
                )
                self.assertEqual(
                    payload["source"]["source_file"],
                    record["source_file"],
                )

    def test_chat_role_and_difficulty_filters_are_applied(self):
        record = next(
            row for row in load_verified_records()
            if row["subject"] == "dsa" and row["difficulty"] == "Intermediate"
        )
        response = self.client.post(
            "/api/v1/chat",
            json={
                "message": record["question"],
                "job_role": "Java Developer",
                "subject": "DSA",
                "difficulty": "Intermediate",
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(payload["source"]["subject"], "DSA")
        self.assertEqual(payload["source"]["difficulty"], "Intermediate")

    def test_chat_rejects_invalid_difficulty_filter(self):
        response = self.client.post(
            "/api/v1/chat",
            json={"message": "What is a class?", "difficulty": "Expert"},
        )
        self.assertEqual(response.status_code, 422)

    def test_resume_analysis_matches_both_frontend_contracts(self):
        for target_role in ("General", "Python Developer"):
            with self.subTest(target_role=target_role):
                response = self.client.post(
                    "/api/v1/resume/analyze",
                    data={
                        "target_role": target_role,
                        "job_description": "",
                    },
                    files={
                        "file": (
                            "resume.txt",
                            b"Python developer. Skills: Python, APIs, SQL. "
                            b"Projects: built a web service.",
                            "text/plain",
                        )
                    },
                )

                self.assertEqual(response.status_code, 200, response.text)
                payload = response.json()
                self.assertEqual(payload["filename"], "resume.txt")
                self.assertEqual(
                    payload["analysis"]["target_role"],
                    target_role,
                )
                self.assertIn("skillsFound", payload["analysis"])
                self.assertIn("score", payload["analysis"])

    def test_resume_upload_accepts_file_and_indexes_via_pipeline(self):
        class FakeResumePipeline:
            def process_resume(self, file_path):
                resume_path = Path(file_path)
                if resume_path.read_text(encoding="utf-8") != (
                    "Python developer with API experience"
                ):
                    raise AssertionError("uploaded resume content changed")
                return {
                    "resume_id": resume_path.stem,
                    "total_chunks": 1,
                }

        with patch.object(
            app_module,
            "get_resume_rag",
            return_value=FakeResumePipeline(),
        ):
            response = self.client.post(
                "/api/v1/resume/upload",
                files={
                    "file": (
                        "resume.txt",
                        b"Python developer with API experience",
                        "text/plain",
                    )
                },
            )

        stored_path = None
        try:
            self.assertEqual(response.status_code, 200, response.text)
            payload = response.json()
            self.assertTrue(payload["success"])
            self.assertEqual(payload["total_chunks"], 1)
            stored_path = app_module.UPLOAD_DIR / f"{payload['resume_id']}.txt"
            self.assertTrue(stored_path.is_file())
        finally:
            if stored_path is not None:
                stored_path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
