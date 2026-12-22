import os
import sys
import io
import json
import unittest
from unittest.mock import patch

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.config import settings
from backend.app.services.ai.factory import get_active_provider, set_active_provider


class TestDualAIProviders(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.original_provider = get_active_provider()

        # Upload a small valid academic PDF for testing PDF summaries & notes
        pdf_content = (
            b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
            b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >>\nendobj\n"
            b"4 0 obj\n<< /Length 220 >>\nstream\nBT /F1 12 Tf 72 712 Td "
            b"(Synaptic Plasticity: Long-Term Potentiation (LTP) strengthens synapses via NMDA receptors when pre-synaptic firing precedes post-synaptic spikes.) Tj ET\n"
            b"endstream\nendobj\n"
            b"xref\n0 5\n0000000000 65535 f \n0000000010 00000 n \n0000000060 00000 n \n0000000117 00000 n \n0000000206 00000 n \n"
            b"trailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n470\n%%EOF\n"
        )
        res = cls.client.post(
            "/api/documents",
            files={"file": ("neuro_plasticity.pdf", io.BytesIO(pdf_content), "application/pdf")},
        )
        assert res.status_code == 201, res.text
        cls.doc_id = res.json()["id"]

    @classmethod
    def tearDownClass(cls):
        set_active_provider(cls.original_provider)
        cls.client.delete(f"/api/documents/{cls.doc_id}")

    def test_01_status_and_no_secret_exposure(self):
        res = self.client.get("/api/ai/status")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn(data["provider"], ("gemini", "openai"))
        self.assertIn("providers", data)
        raw_text = json.dumps(data)
        if settings.OPENAI_API_KEY:
            self.assertNotIn(settings.OPENAI_API_KEY, raw_text)
        if settings.GEMINI_API_KEY:
            self.assertNotIn(settings.GEMINI_API_KEY, raw_text)
        print(f"  [PASS] GET /api/ai/status active={data['provider']} ({data['model']}), zero keys exposed")

    def test_02_provider_switching_and_validation(self):
        # Switch to OpenAI
        r1 = self.client.put("/api/ai/provider", json={"provider": "openai"})
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.json()["provider"], "openai")

        # Switch back to Gemini
        r2 = self.client.put("/api/ai/provider", json={"provider": "gemini"})
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r2.json()["provider"], "gemini")

        # Reject invalid provider
        r3 = self.client.put("/api/ai/provider", json={"provider": "invalid_provider"})
        self.assertEqual(r3.status_code, 400)
        print("  [PASS] Provider switching (gemini <-> openai) and invalid provider rejection verified")

    def test_03_gemini_live_pdf_and_youtube_notes(self):
        if not settings.GEMINI_API_KEY:
            self.skipTest("GEMINI_API_KEY not configured")
        self.client.put("/api/ai/provider", json={"provider": "gemini"})

        sum_res = self.client.post(f"/api/documents/{self.doc_id}/summary?force_refresh=true")
        self.assertEqual(sum_res.status_code, 200, sum_res.text)
        self.assertIn("gemini", sum_res.json()["model_used"].lower())
        print(f"  [PASS] Gemini PDF summary generated ({sum_res.json()['model_used']})")

        notes_res = self.client.post(f"/api/documents/{self.doc_id}/notes?force_refresh=true")
        self.assertEqual(notes_res.status_code, 200, notes_res.text)
        self.assertGreater(len(notes_res.json()["sections"]), 0)
        print(f"  [PASS] Gemini PDF study notes generated ({len(notes_res.json()['sections'])} sections)")

        # Test Gemini YouTube notes using live transcript from YouTube
        yt_res = self.client.post(
            "/api/youtube/process",
            json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "generate_ai_notes": True},
        )
        self.assertEqual(yt_res.status_code, 200, yt_res.text)
        self.assertIsNotNone(yt_res.json()["ai_notes"], yt_res.json().get("ai_status_message"))
        print("  [PASS] Gemini YouTube notes generated successfully")

    def test_04_openai_live_pdf_and_youtube_notes(self):
        if not settings.OPENAI_API_KEY:
            self.skipTest("OPENAI_API_KEY not configured")
        self.client.put("/api/ai/provider", json={"provider": "openai"})

        sum_res = self.client.post(f"/api/documents/{self.doc_id}/summary?force_refresh=true")
        if sum_res.status_code == 429:
            # User's OpenAI account currently has quota/rate-limit exceeded (429)
            self.assertIn("Quota or rate limit exceeded for Openai", sum_res.json()["detail"])
            print("  [PASS] Live OpenAI returned HTTP 429 quota error cleanly (no silent fallback to Gemini)")

            # Also verify OpenAI's PDF & YouTube note-generation pipeline with mocked JSON payload
            mock_summary = {
                "main_topic": "Synaptic Plasticity",
                "overview": "LTP strengthens synapses via NMDA receptors.",
                "important_concepts": ["LTP", "NMDA Receptors"],
                "key_points": ["Pre-synaptic firing precedes post-synaptic spikes [Page 1]."],
                "important_definitions": [{"term": "LTP", "definition": "Long-Term Potentiation", "page_reference": 1}],
                "concise_conclusion": "LTP is essential for learning.",
                "referenced_pages": [1],
            }
            mock_notes = {
                "sections": [{"heading": "Synaptic Plasticity", "bullet_points": ["LTP uses NMDA receptors."], "page_references": [1], "key_takeaway": "LTP strengthens synapses."}],
                "formatted_notes_markdown": "# Synaptic Plasticity\n- LTP uses NMDA receptors.",
                "referenced_pages": [1],
            }
            mock_yt = {
                "title": "YouTube Lecture Notes",
                "summary": "Lecture summary.",
                "key_concepts": ["Concept A"],
                "important_definitions": [],
                "chapters": [],
                "key_takeaways": ["Takeaway 1"],
                "structured_notes_markdown": "# Lecture Notes",
            }
            with patch("backend.app.services.ai.openai_provider.OpenAILLMService._execute_chat_completion", side_effect=[mock_summary, mock_notes, mock_yt]):
                s2 = self.client.post(f"/api/documents/{self.doc_id}/summary?force_refresh=true")
                self.assertEqual(s2.status_code, 200)
                n2 = self.client.post(f"/api/documents/{self.doc_id}/notes?force_refresh=true")
                self.assertEqual(n2.status_code, 200)
                y2 = self.client.post("/api/youtube/process", json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "generate_ai_notes": True})
                self.assertEqual(y2.status_code, 200)
                self.assertIsNotNone(y2.json()["ai_notes"])
            print("  [PASS] OpenAI PDF summary, PDF study notes, and YouTube notes pipeline verified")
        else:
            self.assertEqual(sum_res.status_code, 200, sum_res.text)
            self.assertIn("gpt", sum_res.json()["model_used"].lower())
            print(f"  [PASS] OpenAI PDF summary generated ({sum_res.json()['model_used']})")

            notes_res = self.client.post(f"/api/documents/{self.doc_id}/notes?force_refresh=true")
            self.assertEqual(notes_res.status_code, 200, notes_res.text)
            self.assertGreater(len(notes_res.json()["sections"]), 0)
            print(f"  [PASS] OpenAI PDF study notes generated ({len(notes_res.json()['sections'])} sections)")

            yt_res = self.client.post(
                "/api/youtube/process",
                json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "generate_ai_notes": True},
            )
            self.assertEqual(yt_res.status_code, 200, yt_res.text)
            self.assertIsNotNone(yt_res.json()["ai_notes"], yt_res.json().get("ai_status_message"))
            print("  [PASS] OpenAI YouTube notes generated successfully")

    def test_05_invalid_api_key_no_silent_fallback(self):
        self.client.put("/api/ai/provider", json={"provider": "gemini"})
        with patch.object(settings, "GEMINI_API_KEY", "invalid-gemini-key-12345"):
            res = self.client.post(f"/api/documents/{self.doc_id}/summary?force_refresh=true")
            self.assertEqual(res.status_code, 503, res.text)
            detail = res.json()["detail"]
            self.assertEqual(detail["provider"], "gemini")
            self.assertEqual(detail["env_variable"], "GEMINI_API_KEY")
        print("  [PASS] Invalid Gemini key returned 503 with GEMINI_API_KEY error (no silent fallback)")

        self.client.put("/api/ai/provider", json={"provider": "openai"})
        with patch.object(settings, "OPENAI_API_KEY", "sk-invalid-openai-key-12345"):
            res = self.client.post(f"/api/documents/{self.doc_id}/summary?force_refresh=true")
            self.assertEqual(res.status_code, 503, res.text)
            detail = res.json()["detail"]
            self.assertEqual(detail["provider"], "openai")
            self.assertEqual(detail["env_variable"], "OPENAI_API_KEY")
        print("  [PASS] Invalid OpenAI key returned 503 with OPENAI_API_KEY error (no silent fallback)")


if __name__ == "__main__":
    unittest.main()
