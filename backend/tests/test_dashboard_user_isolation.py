import io
import unittest
import uuid
from unittest.mock import patch
from fastapi.testclient import TestClient

from backend.app.main import app


class TestDashboardUserIsolation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        suffix = uuid.uuid4().hex[:8]
        cls.email_a = f"iso_a_{suffix}@example.com"
        cls.email_b = f"iso_b_{suffix}@example.com"
        cls.password = "StrongPass123!"

        reg_a = cls.client.post(
            "/api/auth/register",
            json={"email": cls.email_a, "password": cls.password, "full_name": "Account A"},
        )
        assert reg_a.status_code == 201, reg_a.text
        cls.headers_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}

        reg_b = cls.client.post(
            "/api/auth/register",
            json={"email": cls.email_b, "password": cls.password, "full_name": "Account B"},
        )
        assert reg_b.status_code == 201, reg_b.text
        cls.headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

    def _assert_zero_activity(self, headers: dict):
        docs = self.client.get("/api/documents", headers=headers)
        self.assertEqual(docs.status_code, 200)
        self.assertEqual(docs.json(), [])

        yt = self.client.get("/api/youtube/notes", headers=headers)
        self.assertEqual(yt.status_code, 200)
        self.assertEqual(yt.json(), [])

        quizzes = self.client.get("/api/quizzes", headers=headers)
        self.assertEqual(quizzes.status_code, 200)
        self.assertEqual(quizzes.json(), [])

        attempts = self.client.get("/api/quizzes/attempts/history", headers=headers)
        self.assertEqual(attempts.status_code, 200)
        self.assertEqual(attempts.json(), [])

        decks = self.client.get("/api/flashcards/decks", headers=headers)
        self.assertEqual(decks.status_code, 200)
        self.assertEqual(decks.json(), [])

        due = self.client.get("/api/flashcards/due", headers=headers)
        self.assertEqual(due.status_code, 200)
        self.assertEqual(due.json(), [])

        metrics = self.client.get("/api/quizzes/summary/metrics", headers=headers)
        self.assertEqual(metrics.status_code, 200)
        m = metrics.json()
        self.assertEqual(m["total_cards"], 0)
        self.assertEqual(m["due_today_count"], 0)
        self.assertEqual(m["total_quizzes"], 0)
        self.assertEqual(m["total_attempts"], 0)
        self.assertEqual(m["average_quiz_score"], 0.0)

    def test_new_accounts_start_at_zero_and_stay_isolated(self):
        # 1 & 2. Both new accounts start with 0 activity
        self._assert_zero_activity(self.headers_a)
        self._assert_zero_activity(self.headers_b)

        # 3. Account A uploads a PDF, generates a quiz, submits an attempt, and generates flashcards
        pdf_content = (
            b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
            b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >>\nendobj\n"
            b"4 0 obj\n<< /Length 75 >>\nstream\nBT /F1 12 Tf 72 712 Td (Cellular respiration produces ATP in mitochondria.) Tj ET\nendstream\nendobj\n"
            b"xref\n0 5\n0000000000 65535 f \n0000000010 00000 n \n0000000060 00000 n \n0000000117 00000 n \n0000000206 00000 n \n"
            b"trailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n331\n%%EOF\n"
        )
        up_res = self.client.post(
            "/api/documents",
            files={"file": ("biology_notes.pdf", io.BytesIO(pdf_content), "application/pdf")},
            headers=self.headers_a,
        )
        self.assertEqual(up_res.status_code, 201, up_res.text)
        doc_a_id = up_res.json()["id"]

        # Force fallback deterministic quiz/flashcards so no external LLM call is needed
        with patch(
            "backend.app.services.quiz_service.get_llm_service",
            side_effect=RuntimeError("use fallback"),
        ):
            quiz_res = self.client.post(
                "/api/quizzes/generate",
                json={"source_type": "pdf", "document_id": doc_a_id, "question_count": 3, "difficulty": "Medium"},
                headers=self.headers_a,
            )
            self.assertEqual(quiz_res.status_code, 201, quiz_res.text)
            quiz_a_id = quiz_res.json()["id"]

            deck_res = self.client.post(
                "/api/flashcards/generate",
                json={"source_type": "pdf", "document_id": doc_a_id, "card_count": 3},
                headers=self.headers_a,
            )
            self.assertEqual(deck_res.status_code, 201, deck_res.text)
            deck_a_id = deck_res.json()["id"]

        sub_res = self.client.post(
            f"/api/quizzes/{quiz_a_id}/submit",
            json={"selected_answers": {0: 0, 1: 0, 2: 0}},
            headers=self.headers_a,
        )
        self.assertEqual(sub_res.status_code, 200, sub_res.text)

        # 4. Account A sees its own data
        self.assertEqual(len(self.client.get("/api/documents", headers=self.headers_a).json()), 1)
        self.assertEqual(len(self.client.get("/api/quizzes", headers=self.headers_a).json()), 1)
        self.assertEqual(len(self.client.get("/api/quizzes/attempts/history", headers=self.headers_a).json()), 1)
        self.assertGreater(len(self.client.get("/api/flashcards/due", headers=self.headers_a).json()), 0)

        metrics_a = self.client.get("/api/quizzes/summary/metrics", headers=self.headers_a).json()
        self.assertEqual(metrics_a["total_quizzes"], 1)
        self.assertEqual(metrics_a["total_attempts"], 1)
        self.assertGreater(metrics_a["total_cards"], 0)
        self.assertGreater(metrics_a["due_today_count"], 0)

        # 5. Account B still sees zero activity across all endpoints
        self._assert_zero_activity(self.headers_b)

        # 6. Account B cannot access Account A's records via direct API calls
        self.assertEqual(self.client.get(f"/api/documents/{doc_a_id}", headers=self.headers_b).status_code, 403)
        self.assertEqual(self.client.get(f"/api/quizzes/{quiz_a_id}", headers=self.headers_b).status_code, 403)
        self.assertEqual(self.client.get(f"/api/flashcards/decks/{deck_a_id}", headers=self.headers_b).status_code, 403)
        self.assertEqual(
            self.client.post(
                "/api/quizzes/generate",
                json={"source_type": "pdf", "document_id": doc_a_id, "question_count": 3, "difficulty": "Medium"},
                headers=self.headers_b,
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/api/flashcards/generate",
                json={"source_type": "pdf", "document_id": doc_a_id, "card_count": 3},
                headers=self.headers_b,
            ).status_code,
            403,
        )

        # Cleanup Account A's test artifacts
        self.client.delete(f"/api/quizzes/{quiz_a_id}", headers=self.headers_a)
        self.client.delete(f"/api/flashcards/decks/{deck_a_id}", headers=self.headers_a)
        self.client.delete(f"/api/documents/{doc_a_id}", headers=self.headers_a)


if __name__ == "__main__":
    unittest.main()
