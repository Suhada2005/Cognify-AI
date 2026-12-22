import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.config import settings
from backend.app.schemas.youtube import (
    TranscriptSnippet,
    YouTubeTranscriptResponse,
    YouTubeAINotesResponse,
)
from backend.app.services.ai import factory as ai_factory
from backend.app.services.ai.gemini_provider import GeminiLLMService


class TestYouTubeProviderSelection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_youtube_uses_gemini_when_gemini_is_active_even_if_openai_configured(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            state_file = Path(tmpdir) / "ai_provider_config.json"
            mock_transcript = YouTubeTranscriptResponse(
                video_id="dQw4w9WgXcQ",
                video_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                language="en",
                is_generated=False,
                total_snippets=1,
                total_words=6,
                total_duration_seconds=5.0,
                duration_formatted="00:05",
                snippets=[
                    TranscriptSnippet(
                        text="Synaptic plasticity strengthens neural connections.",
                        start=0.0,
                        duration=5.0,
                        timestamp_formatted="00:00",
                    )
                ],
                full_transcript_text="Synaptic plasticity strengthens neural connections.",
                fetched_at=datetime.now(timezone.utc),
            )
            mock_notes = YouTubeAINotesResponse(
                video_id="dQw4w9WgXcQ",
                video_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                title="Synaptic Plasticity",
                concise_summary="Summary of synaptic plasticity.",
                key_concepts=["Synaptic Plasticity"],
                important_definitions=[],
                chapters=[],
                important_takeaways=["Neural connections strengthen with use."],
                structured_notes_markdown="# Synaptic Plasticity",
                model_used="gemini-3.5-flash-lite",
                generated_at=datetime.now(timezone.utc),
            )

            with (
                patch.object(ai_factory, "_PROVIDER_STATE_FILE", state_file),
                patch.object(settings, "GEMINI_API_KEY", "test-gemini-key"),
                patch.object(settings, "GEMINI_MODEL", "gemini-3.5-flash-lite"),
                patch.object(settings, "OPENAI_API_KEY", "test-openai-key"),
                patch.object(settings, "OPENAI_MODEL", "gpt-4o-mini"),
                patch(
                    "backend.app.routers.youtube.youtube_service.fetch_video_transcript",
                    return_value=mock_transcript,
                ),
                patch.object(
                    GeminiLLMService,
                    "generate_youtube_notes",
                    new=AsyncMock(return_value=mock_notes),
                ) as mock_gemini_yt,
            ):
                # Switch to OpenAI then back to Gemini via API to verify persistence
                r_openai = self.client.put("/api/ai/provider", json={"provider": "openai"})
                self.assertEqual(r_openai.status_code, 200)
                self.assertEqual(json.loads(state_file.read_text(encoding="utf-8"))["provider"], "openai")

                r_gemini = self.client.put("/api/ai/provider", json={"provider": "gemini"})
                self.assertEqual(r_gemini.status_code, 200)
                self.assertEqual(json.loads(state_file.read_text(encoding="utf-8"))["provider"], "gemini")

                status_res = self.client.get("/api/ai/status")
                self.assertEqual(status_res.status_code, 200)
                self.assertEqual(status_res.json()["provider"], "gemini")
                self.assertEqual(status_res.json()["model"], "gemini-3.5-flash-lite")

                yt_res = self.client.post(
                    "/api/youtube/process",
                    json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "generate_ai_notes": True},
                )
                self.assertEqual(yt_res.status_code, 200, yt_res.text)
                body = yt_res.json()
                self.assertIsNotNone(body["ai_notes"], body.get("ai_status_message"))
                self.assertEqual(body["ai_notes"]["model_used"], "gemini-3.5-flash-lite")
                mock_gemini_yt.assert_awaited_once()

    def test_no_silent_fallback_to_openai_when_gemini_key_missing(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            state_file = Path(tmpdir) / "ai_provider_config.json"
            state_file.write_text(json.dumps({"provider": "gemini"}), encoding="utf-8")

            mock_transcript = YouTubeTranscriptResponse(
                video_id="dQw4w9WgXcQ",
                video_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                language="en",
                is_generated=False,
                total_snippets=1,
                total_words=4,
                total_duration_seconds=3.0,
                duration_formatted="00:03",
                snippets=[
                    TranscriptSnippet(
                        text="Test transcript line.",
                        start=0.0,
                        duration=3.0,
                        timestamp_formatted="00:00",
                    )
                ],
                full_transcript_text="Test transcript line.",
                fetched_at=datetime.now(timezone.utc),
            )

            with (
                patch.object(ai_factory, "_PROVIDER_STATE_FILE", state_file),
                patch.object(settings, "GEMINI_API_KEY", ""),
                patch.object(settings, "OPENAI_API_KEY", "test-openai-key"),
                patch(
                    "backend.app.routers.youtube.youtube_service.fetch_video_transcript",
                    return_value=mock_transcript,
                ),
            ):
                yt_res = self.client.post(
                    "/api/youtube/process",
                    json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "generate_ai_notes": True},
                )
                self.assertEqual(yt_res.status_code, 200)
                body = yt_res.json()
                self.assertIsNone(body["ai_notes"])
                self.assertIn("GEMINI_API_KEY", body["ai_status_message"])


if __name__ == "__main__":
    unittest.main()
