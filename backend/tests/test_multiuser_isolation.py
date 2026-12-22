import os
import sys
import uuid
import unittest
import io

# Ensure standard UTF-8 console output on Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from fastapi.testclient import TestClient
from backend.app.main import app

STORAGE_DIR = os.path.join(PROJECT_ROOT, "backend", "storage")


class TestMultiUserIsolation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.suffix = uuid.uuid4().hex[:8]

        # Register User A
        cls.email_a = f"alice_{cls.suffix}@example.com"
        cls.password_a = "StrongPassAlice123!"
        reg_a = cls.client.post(
            "/api/auth/register",
            json={
                "email": cls.email_a,
                "password": cls.password_a,
                "full_name": "Alice Tester",
            },
        )
        assert reg_a.status_code == 201, f"Failed to register Alice: {reg_a.text}"

        login_a = cls.client.post(
            "/api/auth/login",
            json={"email": cls.email_a, "password": cls.password_a},
        )
        assert login_a.status_code == 200, f"Failed to login Alice: {login_a.text}"
        cls.token_a = login_a.json()["access_token"]
        cls.headers_a = {"Authorization": f"Bearer {cls.token_a}"}

        # Register User B
        cls.email_b = f"bob_{cls.suffix}@example.com"
        cls.password_b = "StrongPassBob123!"
        reg_b = cls.client.post(
            "/api/auth/register",
            json={
                "email": cls.email_b,
                "password": cls.password_b,
                "full_name": "Bob Tester",
            },
        )
        assert reg_b.status_code == 201, f"Failed to register Bob: {reg_b.text}"

        login_b = cls.client.post(
            "/api/auth/login",
            json={"email": cls.email_b, "password": cls.password_b},
        )
        assert login_b.status_code == 200, f"Failed to login Bob: {login_b.text}"
        cls.token_b = login_b.json()["access_token"]
        cls.headers_b = {"Authorization": f"Bearer {cls.token_b}"}

        print("\n============================================================")
        print("STARTING MULTI-USER DATA ISOLATION & ACCESS CONTROL TESTS")
        print("============================================================\n")

    # -------------------------------------------------------------------------
    # 1. Document Upload & Cross-Tenant Isolation
    # -------------------------------------------------------------------------
    def test_01_document_cross_tenant_isolation(self):
        print("\n[TEST 1] Document Multi-User Isolation")
        # Minimal valid PDF file in memory
        pdf_content = (
            b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
            b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >>\nendobj\n"
            b"4 0 obj\n<< /Length 44 >>\nstream\nBT /F1 12 Tf 72 712 Td (Alice Confidential Research) Tj ET\nendstream\nendobj\n"
            b"xref\n0 5\n0000000000 65535 f \n0000000010 00000 n \n0000000060 00000 n \n0000000117 00000 n \n0000000206 00000 n \n"
            b"trailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n300\n%%EOF\n"
        )
        files = {"file": ("alice_doc.pdf", io.BytesIO(pdf_content), "application/pdf")}
        upload_res = self.client.post("/api/documents", files=files, headers=self.headers_a)
        self.assertEqual(upload_res.status_code, 201, upload_res.text)
        doc_a_id = upload_res.json()["id"]
        print(f"  [PASS] Alice successfully uploaded document {doc_a_id}")

        # Alice accesses her own document -> 200
        get_res_a = self.client.get(f"/api/documents/{doc_a_id}", headers=self.headers_a)
        self.assertEqual(get_res_a.status_code, 200)
        print("  [PASS] Alice can access her own document (HTTP 200)")

        # Bob attempts to access Alice's document -> 403 Forbidden
        get_res_b = self.client.get(f"/api/documents/{doc_a_id}", headers=self.headers_b)
        self.assertEqual(get_res_b.status_code, 403, f"Expected 403 but got {get_res_b.status_code}")
        print("  [PASS] Bob access to Alice's document is blocked with HTTP 403 Forbidden")

        # Bob attempts to access summary or notes of Alice's document -> 403 Forbidden
        sum_res_b = self.client.get(f"/api/documents/{doc_a_id}/summary", headers=self.headers_b)
        self.assertEqual(sum_res_b.status_code, 403)
        notes_res_b = self.client.get(f"/api/documents/{doc_a_id}/notes", headers=self.headers_b)
        self.assertEqual(notes_res_b.status_code, 403)
        print("  [PASS] Bob access to Alice's document summary & notes is blocked with HTTP 403")

        # Check list documents: Alice sees it, Bob does not
        list_a = self.client.get("/api/documents", headers=self.headers_a).json()
        doc_ids_a = [d["id"] for d in list_a]
        self.assertIn(doc_a_id, doc_ids_a)

        list_b = self.client.get("/api/documents", headers=self.headers_b).json()
        doc_ids_b = [d["id"] for d in list_b]
        self.assertNotIn(doc_a_id, doc_ids_b)
        print("  [PASS] Document list isolation verified: Alice sees doc, Bob does not")

    # -------------------------------------------------------------------------
    # 2. Quiz Generation & Cross-Tenant Isolation
    # -------------------------------------------------------------------------
    def test_02_quiz_cross_tenant_isolation(self):
        print("\n[TEST 2] Quiz Multi-User Isolation")
        # Alice generates a quiz
        gen_res = self.client.post(
            "/api/quizzes/generate",
            json={
                "source_type": "pdf",
                "document_id": "doc-1",
                "question_count": 3,
                "difficulty": "Medium",
            },
            headers=self.headers_a,
        )
        self.assertEqual(gen_res.status_code, 201, gen_res.text)
        quiz_a_id = gen_res.json()["id"]
        print(f"  [PASS] Alice generated private quiz: {quiz_a_id}")

        # Alice accesses her own quiz -> 200
        get_res_a = self.client.get(f"/api/quizzes/{quiz_a_id}", headers=self.headers_a)
        self.assertEqual(get_res_a.status_code, 200)
        print("  [PASS] Alice can retrieve her quiz (HTTP 200)")

        # Bob attempts to get Alice's quiz -> 403 Forbidden
        get_res_b = self.client.get(f"/api/quizzes/{quiz_a_id}", headers=self.headers_b)
        self.assertEqual(get_res_b.status_code, 403)
        print("  [PASS] Bob access to Alice's quiz blocked with HTTP 403 Forbidden")

        # Bob attempts to submit answers to Alice's quiz -> 403 Forbidden
        submit_res_b = self.client.post(
            f"/api/quizzes/{quiz_a_id}/submit",
            json={"selected_answers": {0: 1, 1: 2, 2: 0}},
            headers=self.headers_b,
        )
        self.assertEqual(submit_res_b.status_code, 403)
        print("  [PASS] Bob submission to Alice's quiz blocked with HTTP 403 Forbidden")

        # Bob attempts to delete Alice's quiz -> 403 Forbidden
        del_res_b = self.client.delete(f"/api/quizzes/{quiz_a_id}", headers=self.headers_b)
        self.assertEqual(del_res_b.status_code, 403)
        print("  [PASS] Bob deletion of Alice's quiz blocked with HTTP 403 Forbidden")

        # Alice can submit attempt to her own quiz -> 200
        submit_res_a = self.client.post(
            f"/api/quizzes/{quiz_a_id}/submit",
            json={"selected_answers": {0: 0, 1: 0, 2: 0}},
            headers=self.headers_a,
        )
        self.assertEqual(submit_res_a.status_code, 200)
        print("  [PASS] Alice submitted attempt to her quiz (HTTP 200)")

        # Alice can delete her own quiz -> 200
        del_res_a = self.client.delete(f"/api/quizzes/{quiz_a_id}", headers=self.headers_a)
        self.assertEqual(del_res_a.status_code, 200)
        print("  [PASS] Alice successfully deleted her own quiz (HTTP 200)")

    # -------------------------------------------------------------------------
    # 3. Flashcard Deck Generation & Cross-Tenant Isolation
    # -------------------------------------------------------------------------
    def test_03_flashcard_cross_tenant_isolation(self):
        print("\n[TEST 3] Flashcard Deck Multi-User Isolation")
        # Alice generates a flashcard deck
        gen_res = self.client.post(
            "/api/flashcards/generate",
            json={
                "source_type": "pdf",
                "document_id": "doc-1",
                "card_count": 4,
            },
            headers=self.headers_a,
        )
        self.assertEqual(gen_res.status_code, 201, gen_res.text)
        deck_a_id = gen_res.json()["id"]
        print(f"  [PASS] Alice generated private flashcard deck: {deck_a_id}")

        # Alice retrieves her own deck -> 200
        get_res_a = self.client.get(f"/api/flashcards/decks/{deck_a_id}", headers=self.headers_a)
        self.assertEqual(get_res_a.status_code, 200)
        print("  [PASS] Alice retrieved her own deck (HTTP 200)")

        # Bob attempts to get Alice's deck -> 403 Forbidden
        get_res_b = self.client.get(f"/api/flashcards/decks/{deck_a_id}", headers=self.headers_b)
        self.assertEqual(get_res_b.status_code, 403)
        print("  [PASS] Bob access to Alice's deck blocked with HTTP 403 Forbidden")

        # Bob attempts to delete Alice's deck -> 403 Forbidden
        del_res_b = self.client.delete(f"/api/flashcards/decks/{deck_a_id}", headers=self.headers_b)
        self.assertEqual(del_res_b.status_code, 403)
        print("  [PASS] Bob deletion of Alice's deck blocked with HTTP 403 Forbidden")

        # Alice can delete her own deck -> 200
        del_res_a = self.client.delete(f"/api/flashcards/decks/{deck_a_id}", headers=self.headers_a)
        self.assertEqual(del_res_a.status_code, 200)
        print("  [PASS] Alice successfully deleted her own deck (HTTP 200)")

    # -------------------------------------------------------------------------
    # 4. Guest / Demo Mode Preservation
    # -------------------------------------------------------------------------
    def test_04_guest_demo_mode_operational(self):
        print("\n[TEST 4] Guest / Demo Mode Preservation")
        # Unauthenticated request to list quizzes -> 200
        quizzes_res = self.client.get("/api/quizzes")
        self.assertEqual(quizzes_res.status_code, 200)
        self.assertIsInstance(quizzes_res.json(), list)
        print(f"  [PASS] Guest listed quizzes: {len(quizzes_res.json())} items found")

        # Unauthenticated request to list flashcard decks -> 200
        decks_res = self.client.get("/api/flashcards/decks")
        self.assertEqual(decks_res.status_code, 200)
        self.assertIsInstance(decks_res.json(), list)
        print(f"  [PASS] Guest listed flashcard decks: {len(decks_res.json())} items found")

        # Unauthenticated request for due flashcards -> 200
        due_res = self.client.get("/api/flashcards/due")
        self.assertEqual(due_res.status_code, 200)
        print("  [PASS] Guest retrieved due flashcards (HTTP 200)")

        # Unauthenticated request for summary metrics -> 200
        metrics_res = self.client.get("/api/quizzes/summary/metrics")
        self.assertEqual(metrics_res.status_code, 200)
        print("  [PASS] Guest retrieved retention metrics (HTTP 200)")

        # Unauthenticated upload works (guest document)
        pdf_content = (
            b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
            b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >>\nendobj\n"
            b"4 0 obj\n<< /Length 32 >>\nstream\nBT /F1 12 Tf 72 712 Td (Guest PDF Note) Tj ET\nendstream\nendobj\n"
            b"xref\n0 5\n0000000000 65535 f \n0000000010 00000 n \n0000000060 00000 n \n0000000117 00000 n \n0000000206 00000 n \n"
            b"trailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n300\n%%EOF\n"
        )
        files = {"file": ("guest_doc.pdf", io.BytesIO(pdf_content), "application/pdf")}
        guest_upload = self.client.post("/api/documents", files=files)
        self.assertEqual(guest_upload.status_code, 201)
        guest_doc_id = guest_upload.json()["id"]
        print(f"  [PASS] Guest uploaded document {guest_doc_id} successfully")

        # Guest document is accessible publicly
        guest_doc_res = self.client.get(f"/api/documents/{guest_doc_id}")
        self.assertEqual(guest_doc_res.status_code, 200)
        print("  [PASS] Guest document is accessible to unauthenticated callers (HTTP 200)")

    # -------------------------------------------------------------------------
    # 5. Legacy Storage File Integrity
    # -------------------------------------------------------------------------
    def test_05_legacy_storage_file_integrity(self):
        print("\n[TEST 5] Legacy Data File Integrity")
        quizzes_path = os.path.join(STORAGE_DIR, "quizzes.json")
        flashcards_path = os.path.join(STORAGE_DIR, "flashcards.json")
        attempts_path = os.path.join(STORAGE_DIR, "quiz_attempts.json")

        self.assertTrue(os.path.exists(quizzes_path), "quizzes.json missing")
        self.assertTrue(os.path.exists(flashcards_path), "flashcards.json missing")
        self.assertTrue(os.path.exists(attempts_path), "quiz_attempts.json missing")
        print("  [PASS] All legacy storage files (quizzes, flashcards, attempts) remain intact")


if __name__ == "__main__":
    unittest.main()
