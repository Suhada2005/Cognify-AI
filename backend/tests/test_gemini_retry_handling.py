import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
import httpx
import openai
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.config import settings
from backend.app.schemas.youtube import TranscriptSnippet, YouTubeTranscriptResponse
from backend.app.services.ai import factory as ai_factory
from backend.app.services.ai.gemini_provider import GeminiLLMService
from backend.app.services.quiz_service import DEMO_DOCUMENT_CONTENTS


def _make_chat_response(payload: dict) -> SimpleNamespace:
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))]
    )


class TestGeminiRetryHandling(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.demo_doc_id = next(iter(DEMO_DOCUMENT_CONTENTS.keys()))
        cls.req = httpx.Request(
            "POST",
            "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        )

    def _post_chat(self):
        return self.client.post(
            "/api/ai/chat",
            json={"document_id": self.demo_doc_id, "message": "Summarize key point.", "history": []},
        )

    def test_503_retry_succeeds_on_third_attempt_and_respects_retry_after(self):
        err_503_with_ra = openai.InternalServerError(
            "Model overloaded",
            response=httpx.Response(503, headers={"retry-after": "2"}, request=self.req),
            body=None,
        )
        err_503_no_ra = openai.InternalServerError(
            "Model overloaded",
            response=httpx.Response(503, request=self.req),
            body=None,
        )
        ok_resp = _make_chat_response({"answer": "Grounded answer.", "citations": []})

        mock_create = AsyncMock(side_effect=[err_503_with_ra, err_503_no_ra, ok_resp])
        sleep_mock = AsyncMock()

        with (
            patch("backend.app.routers.ai.get_llm_service", side_effect=lambda: GeminiLLMService(api_key="secret-key", model="gemini-3.8-flash")),
            patch("openai.resources.chat.completions.AsyncCompletions.create", new=mock_create),
            patch("backend.app.services.ai.openai_provider.asyncio.sleep", new=sleep_mock),
        ):
            res = self._post_chat()
            self.assertEqual(res.status_code, 200, res.text)
            self.assertEqual(res.json()["answer"], "Grounded answer.")
            self.assertEqual(mock_create.await_count, 3)
            self.assertEqual(sleep_mock.await_count, 2)
            # First retry honored Retry-After: 2s
            first_delay = sleep_mock.await_args_list[0].args[0]
            self.assertGreaterEqual(first_delay, 2.0)

    def test_503_exhausted_retries_returns_503_without_leaking_secrets(self):
        err_503 = openai.InternalServerError(
            "This model is currently experiencing high demand.",
            response=httpx.Response(503, request=self.req),
            body=None,
        )
        mock_create = AsyncMock(side_effect=[err_503, err_503, err_503])
        sleep_mock = AsyncMock()

        with (
            patch("backend.app.routers.ai.get_llm_service", side_effect=lambda: GeminiLLMService(api_key="super-secret-key", model="gemini-3.8-flash")),
            patch("openai.resources.chat.completions.AsyncCompletions.create", new=mock_create),
            patch("backend.app.services.ai.openai_provider.asyncio.sleep", new=sleep_mock),
        ):
            res = self._post_chat()
            self.assertEqual(res.status_code, 503, res.text)
            detail = res.json()["detail"]
            self.assertIn("HTTP 503", detail)
            self.assertIn("3 attempts", detail)
            self.assertNotIn("super-secret-key", detail)
            self.assertEqual(mock_create.await_count, 3)
            self.assertEqual(sleep_mock.await_count, 2)

    def test_429_rate_limit_is_not_retried_and_returns_clear_message(self):
        err_429 = openai.RateLimitError(
            "Quota exceeded",
            response=httpx.Response(429, headers={"retry-after": "15"}, request=self.req),
            body=None,
        )
        mock_create = AsyncMock(side_effect=err_429)
        sleep_mock = AsyncMock()

        with (
            patch("backend.app.routers.ai.get_llm_service", side_effect=lambda: GeminiLLMService(api_key="super-secret-key", model="gemini-3.8-flash")),
            patch("openai.resources.chat.completions.AsyncCompletions.create", new=mock_create),
            patch("backend.app.services.ai.openai_provider.asyncio.sleep", new=sleep_mock),
        ):
            res = self._post_chat()
            self.assertEqual(res.status_code, 429, res.text)
            detail = res.json()["detail"]
            self.assertIn("Quota or rate limit exceeded", detail)
            self.assertIn("Retry after 15s", detail)
            self.assertEqual(mock_create.await_count, 1)
            self.assertEqual(sleep_mock.await_count, 0)

    def test_non_retryable_4xx_errors_do_not_retry(self):
        cases = [
            (400, openai.BadRequestError("bad request", response=httpx.Response(400, request=self.req), body=None), 400),
            (401, openai.AuthenticationError("unauthorized", response=httpx.Response(401, request=self.req), body=None), 503),
            (403, openai.PermissionDeniedError("forbidden", response=httpx.Response(403, request=self.req), body=None), 503),
            (404, openai.NotFoundError("not found", response=httpx.Response(404, request=self.req), body=None), 404),
        ]
        for upstream_code, exc, expected_http in cases:
            mock_create = AsyncMock(side_effect=exc)
            sleep_mock = AsyncMock()
            with self.subTest(upstream_code=upstream_code):
                with (
                    patch("backend.app.routers.ai.get_llm_service", side_effect=lambda: GeminiLLMService(api_key="super-secret-key", model="gemini-3.8-flash")),
                    patch("openai.resources.chat.completions.AsyncCompletions.create", new=mock_create),
                    patch("backend.app.services.ai.openai_provider.asyncio.sleep", new=sleep_mock),
                ):
                    res = self._post_chat()
                    self.assertEqual(res.status_code, expected_http, res.text)
                    self.assertEqual(mock_create.await_count, 1)
                    self.assertEqual(sleep_mock.await_count, 0)

    def test_youtube_preserves_transcript_when_503_retries_exhausted(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            state_file = Path(tmpdir) / "ai_provider_config.json"
            state_file.write_text(json.dumps({"provider": "gemini"}), encoding="utf-8")

            mock_transcript = YouTubeTranscriptResponse(
                video_id="dQw4w9WgXcQ",
                video_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                language="en",
                is_generated=False,
                total_snippets=1,
                total_words=5,
                total_duration_seconds=4.0,
                duration_formatted="00:04",
                snippets=[
                    TranscriptSnippet(
                        text="Preserved transcript content here.",
                        start=0.0,
                        duration=4.0,
                        timestamp_formatted="00:00",
                    )
                ],
                full_transcript_text="Preserved transcript content here.",
                fetched_at=datetime.now(timezone.utc),
            )
            err_503 = openai.InternalServerError(
                "Model overloaded",
                response=httpx.Response(503, request=self.req),
                body=None,
            )
            mock_create = AsyncMock(side_effect=[err_503, err_503, err_503])
            sleep_mock = AsyncMock()

            with (
                patch.object(ai_factory, "_PROVIDER_STATE_FILE", state_file),
                patch.object(settings, "GEMINI_API_KEY", "super-secret-key"),
                patch.object(settings, "GEMINI_MODEL", "gemini-3.8-flash"),
                patch.object(settings, "OPENAI_API_KEY", "test-openai-key"),
                patch("backend.app.routers.youtube.youtube_service.fetch_video_transcript", return_value=mock_transcript),
                patch("openai.resources.chat.completions.AsyncCompletions.create", new=mock_create),
                patch("backend.app.services.ai.openai_provider.asyncio.sleep", new=sleep_mock),
            ):
                yt_res = self.client.post(
                    "/api/youtube/process",
                    json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "generate_ai_notes": True},
                )
                self.assertEqual(yt_res.status_code, 200, yt_res.text)
                body = yt_res.json()
                self.assertEqual(body["transcript"]["full_transcript_text"], "Preserved transcript content here.")
                self.assertIsNone(body["ai_notes"])
                self.assertIn("HTTP 503", body["ai_status_message"])
                self.assertEqual(mock_create.await_count, 3)

    def test_connection_error_logs_safe_cause_and_preserves_model(self):
        cause = RuntimeError("Server disconnected without sending a response")
        conn_err = openai.APIConnectionError(message="Connection error.", request=self.req)
        conn_err.__cause__ = cause
        mock_create = AsyncMock(side_effect=[conn_err, conn_err, conn_err])
        sleep_mock = AsyncMock()

        with (
            patch("backend.app.routers.ai.get_llm_service", side_effect=lambda: GeminiLLMService(api_key="super-secret-key", model="gemini-3.5-flash-lite")),
            patch("openai.resources.chat.completions.AsyncCompletions.create", new=mock_create),
            patch("backend.app.services.ai.openai_provider.asyncio.sleep", new=sleep_mock),
        ):
            res = self._post_chat()
            self.assertEqual(res.status_code, 503, res.text)
            detail = res.json()["detail"]
            self.assertIn("gemini-3.5-flash-lite", detail)
            self.assertIn("RuntimeError", detail)
            self.assertNotIn("super-secret-key", detail)
            self.assertEqual(mock_create.await_count, 3)
            self.assertEqual(sleep_mock.await_count, 2)


if __name__ == "__main__":
    unittest.main()
