import unittest
from unittest.mock import AsyncMock, patch
import httpx
import openai
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.config import settings
from backend.app.services.quiz_service import DEMO_DOCUMENT_CONTENTS
from backend.app.services.ai.factory import get_llm_service, get_provider_model, get_provider_catalog
from backend.app.services.ai.gemini_provider import DEFAULT_GEMINI_MODEL, GeminiLLMService, resolve_gemini_model


class TestGeminiModelConfig(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_settings_and_service_use_same_gemini_model(self):
        self.assertEqual(DEFAULT_GEMINI_MODEL, "gemini-3.5-flash-lite")
        with patch.object(settings, "GEMINI_MODEL", "gemini-3.5-flash-lite"), patch.object(
            settings, "GEMINI_API_KEY", "test-gemini-key"
        ):
            status_res = self.client.get("/api/ai/status")
            self.assertEqual(status_res.status_code, 200)
            catalog = {p["id"]: p for p in status_res.json()["providers"]}
            self.assertEqual(catalog["gemini"]["model"], "gemini-3.5-flash-lite")
            self.assertEqual(get_provider_model("gemini"), "gemini-3.5-flash-lite")

            service = get_llm_service(provider_override="gemini")
            self.assertIsInstance(service, GeminiLLMService)
            self.assertEqual(service.model, "gemini-3.5-flash-lite")

        # Verify explicit non-retired model is never silently overridden
        with patch.object(settings, "GEMINI_MODEL", "gemini-3.6-flash"), patch.object(
            settings, "GEMINI_API_KEY", "test-gemini-key"
        ):
            self.assertEqual(get_provider_model("gemini"), "gemini-3.6-flash")
            self.assertEqual(get_llm_service(provider_override="gemini").model, "gemini-3.6-flash")

    def test_retired_gemini_15_upgrades_consistently_to_default(self):
        with patch.object(settings, "GEMINI_MODEL", "gemini-1.5-flash"), patch.object(
            settings, "GEMINI_API_KEY", "test-gemini-key"
        ):
            self.assertEqual(resolve_gemini_model(settings.GEMINI_MODEL), DEFAULT_GEMINI_MODEL)
            catalog = {p["id"]: p for p in get_provider_catalog()}
            self.assertEqual(catalog["gemini"]["model"], DEFAULT_GEMINI_MODEL)
            service = get_llm_service(provider_override="gemini")
            self.assertEqual(service.model, DEFAULT_GEMINI_MODEL)

    def test_rate_limit_and_not_found_errors_preserve_provider_and_hide_keys(self):
        req = httpx.Request("POST", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions")
        resp_429 = httpx.Response(429, headers={"retry-after": "12"}, request=req)
        err_429 = openai.RateLimitError("rate limited", response=resp_429, body=None)

        resp_404 = httpx.Response(404, request=req)
        err_404 = openai.NotFoundError("model not found", response=resp_404, body=None)

        demo_doc_id = next(iter(DEMO_DOCUMENT_CONTENTS.keys()))
        with patch.object(settings, "GEMINI_MODEL", "gemini-3.5-flash-lite"), patch.object(
            settings, "GEMINI_API_KEY", "super-secret-gemini-key"
        ), patch("backend.app.routers.ai.get_llm_service", side_effect=lambda: GeminiLLMService(api_key="super-secret-gemini-key", model="gemini-3.5-flash-lite")):
            with patch("openai.resources.chat.completions.AsyncCompletions.create", new=AsyncMock(side_effect=err_429)):
                res_429 = self.client.post(
                    "/api/ai/chat",
                    json={"document_id": demo_doc_id, "message": "What is this about?", "history": []},
                )
                self.assertEqual(res_429.status_code, 429, res_429.text)
                detail_429 = res_429.json()["detail"]
                self.assertIn("gemini-3.5-flash-lite", detail_429)
                self.assertIn("Retry after 12s", detail_429)
                self.assertNotIn("super-secret-gemini-key", detail_429)

            with patch("openai.resources.chat.completions.AsyncCompletions.create", new=AsyncMock(side_effect=err_404)):
                res_404 = self.client.post(
                    "/api/ai/chat",
                    json={"document_id": demo_doc_id, "message": "What is this about?", "history": []},
                )
                self.assertEqual(res_404.status_code, 404, res_404.text)
                detail_404 = res_404.json()["detail"]
                self.assertIn("GEMINI_MODEL", detail_404)
                self.assertNotIn("super-secret-gemini-key", detail_404)


if __name__ == "__main__":
    unittest.main()
