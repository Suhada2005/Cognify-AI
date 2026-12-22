import os
import sys
sys.path.insert(0, os.path.abspath("."))
import unittest
from unittest.mock import MagicMock, patch
from datetime import datetime, timezone

from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.schemas.youtube import (
    TranscriptSnippet,
    YouTubeProcessRequest,
    YouTubeTranscriptResponse,
    VideoChapter,
    VideoDefinition,
    YouTubeAINotesResponse,
    YouTubeFullProcessResponse,
)
from backend.app.services.youtube_service import (
    extract_youtube_video_id,
    format_seconds_to_timestamp,
    format_duration_readable,
    YouTubeTranscriptService,
    YouTubeInvalidUrlError,
    YouTubeTranscriptsDisabledError,
    YouTubeNoTranscriptFoundError,
    YouTubeVideoUnavailableError,
)
from backend.app.services.ai.openai_provider import OpenAILLMService


class TestYouTubeUrlAndFormatting(unittest.TestCase):
    def test_extract_video_id_standard_url(self):
        url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        self.assertEqual(extract_youtube_video_id(url), "dQw4w9WgXcQ")

    def test_extract_video_id_with_extra_params(self):
        url = "https://www.youtube.com/watch?v=OQ5jsbhAv_M&list=PLUl4u3cNGP631MY999dXhyKy32XE_4-5e&index=19"
        self.assertEqual(extract_youtube_video_id(url), "OQ5jsbhAv_M")

    def test_extract_video_id_short_domain(self):
        url = "https://youtu.be/dQw4w9WgXcQ?t=120"
        self.assertEqual(extract_youtube_video_id(url), "dQw4w9WgXcQ")

    def test_extract_video_id_shorts(self):
        url = "https://www.youtube.com/shorts/dQw4w9WgXcQ"
        self.assertEqual(extract_youtube_video_id(url), "dQw4w9WgXcQ")

    def test_extract_video_id_embed(self):
        url = "https://www.youtube.com/embed/dQw4w9WgXcQ"
        self.assertEqual(extract_youtube_video_id(url), "dQw4w9WgXcQ")

    def test_extract_video_id_raw_11_char(self):
        raw_id = "dQw4w9WgXcQ"
        self.assertEqual(extract_youtube_video_id(raw_id), "dQw4w9WgXcQ")

    def test_extract_video_id_rejects_unsupported_domain(self):
        with self.assertRaises(YouTubeInvalidUrlError):
            extract_youtube_video_id("https://vimeo.com/76979871")

    def test_extract_video_id_rejects_malformed_url(self):
        with self.assertRaises(YouTubeInvalidUrlError):
            extract_youtube_video_id("https://youtube.com/watch")

    def test_extract_video_id_rejects_empty(self):
        with self.assertRaises(YouTubeInvalidUrlError):
            extract_youtube_video_id("   ")

    def test_format_seconds_to_timestamp(self):
        self.assertEqual(format_seconds_to_timestamp(0), "00:00")
        self.assertEqual(format_seconds_to_timestamp(65), "01:05")
        self.assertEqual(format_seconds_to_timestamp(3665), "01:01:05")

    def test_format_duration_readable(self):
        self.assertEqual(format_duration_readable(45), "45s")
        self.assertEqual(format_duration_readable(125), "2m 05s")
        self.assertEqual(format_duration_readable(3665), "1h 01m 05s")


class TestYouTubeSchemas(unittest.TestCase):
    def test_schema_serialization(self):
        now = datetime.now(timezone.utc)
        snippet = TranscriptSnippet(
            text="Hello world of algorithms",
            start=12.5,
            duration=3.0,
            timestamp_formatted="00:12",
        )
        self.assertEqual(snippet.start, 12.5)

        transcript_resp = YouTubeTranscriptResponse(
            video_id="OQ5jsbhAv_M",
            video_url="https://www.youtube.com/watch?v=OQ5jsbhAv_M",
            total_snippets=1,
            total_words=4,
            total_duration_seconds=15.5,
            duration_formatted="15s",
            snippets=[snippet],
            full_transcript_text="Hello world of algorithms",
            fetched_at=now,
        )
        self.assertEqual(transcript_resp.total_words, 4)

        ai_notes = YouTubeAINotesResponse(
            video_id="OQ5jsbhAv_M",
            video_url="https://www.youtube.com/watch?v=OQ5jsbhAv_M",
            concise_summary="Executive lecture summary",
            key_concepts=["Algorithms", "Dynamic Programming"],
            important_definitions=[
                VideoDefinition(term="DP", definition="Dynamic Programming", timestamp="00:00")
            ],
            important_takeaways=["Takeaway 1 with citation [00:12]"],
            structured_notes_markdown="# Notes\n- Point 1",
            timestamped_chapters=[VideoChapter(timestamp="00:00", title="Intro")],
            model_used="mock-model",
            generated_at=now,
        )
        self.assertEqual(len(ai_notes.key_concepts), 2)

        full_resp = YouTubeFullProcessResponse(
            transcript=transcript_resp,
            ai_notes=ai_notes,
            ai_status_message=None,
        )
        self.assertIsNotNone(full_resp.transcript)
        self.assertIsNotNone(full_resp.ai_notes)


class TestYouTubeTranscriptService(unittest.TestCase):
    def test_fetch_video_transcript_mocked(self):
        service = YouTubeTranscriptService()
        mock_raw = [
            {"text": "Welcome to class.", "start": 0.0, "duration": 2.5},
            {"text": "Today we cover memoization.", "start": 2.5, "duration": 3.0},
        ]

        mock_fetched = MagicMock()
        mock_fetched.to_raw_data.return_value = mock_raw
        service.api.fetch = MagicMock(return_value=mock_fetched)

        result = service.fetch_video_transcript("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        self.assertEqual(result.video_id, "dQw4w9WgXcQ")
        self.assertEqual(result.total_snippets, 2)
        self.assertEqual(result.total_words, 7)
        self.assertIn("memoization", result.full_transcript_text)
        self.assertEqual(result.snippets[0].timestamp_formatted, "00:00")
        self.assertEqual(result.snippets[1].timestamp_formatted, "00:02")

    def test_format_transcript_snippets_llm(self):
        snippets = [
            TranscriptSnippet(
                text="Introduction to graph algorithms",
                start=0.0,
                duration=4.0,
                timestamp_formatted="00:00",
            ),
            TranscriptSnippet(
                text="Bellman-Ford relaxation principles",
                start=75.0,
                duration=5.0,
                timestamp_formatted="01:15",
            ),
        ]
        service = OpenAILLMService(api_key="test-placeholder-key")
        formatted = service.format_transcript_snippets(snippets)
        self.assertIn("[00:00] Introduction to graph algorithms", formatted)
        self.assertIn("[01:15] Bellman-Ford relaxation principles", formatted)


class TestYouTubeFastAPIEndpoints(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_transcript_endpoint_invalid_url(self):
        response = self.client.post("/api/youtube/transcript", json={"url": "https://vimeo.com/123"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("detail", response.json())

    def test_process_endpoint_invalid_url(self):
        response = self.client.post("/api/youtube/process", json={"url": "invalid_url_string"})
        self.assertEqual(response.status_code, 400)

    @patch("backend.app.routers.youtube.youtube_service.fetch_video_transcript")
    def test_transcript_endpoint_success(self, mock_fetch):
        now = datetime.now(timezone.utc)
        mock_fetch.return_value = YouTubeTranscriptResponse(
            video_id="dQw4w9WgXcQ",
            video_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            total_snippets=1,
            total_words=4,
            total_duration_seconds=5.0,
            duration_formatted="5s",
            snippets=[
                TranscriptSnippet(
                    text="Hello lecture",
                    start=0.0,
                    duration=5.0,
                    timestamp_formatted="00:00",
                )
            ],
            full_transcript_text="Hello lecture",
            fetched_at=now,
        )

        response = self.client.post(
            "/api/youtube/transcript",
            json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"},
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["video_id"], "dQw4w9WgXcQ")
        self.assertEqual(len(data["snippets"]), 1)

    @patch("backend.app.routers.youtube.youtube_service.fetch_video_transcript")
    def test_process_endpoint_transcript_only(self, mock_fetch):
        now = datetime.now(timezone.utc)
        mock_fetch.return_value = YouTubeTranscriptResponse(
            video_id="dQw4w9WgXcQ",
            video_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            total_snippets=1,
            total_words=4,
            total_duration_seconds=5.0,
            duration_formatted="5s",
            snippets=[
                TranscriptSnippet(
                    text="Hello lecture",
                    start=0.0,
                    duration=5.0,
                    timestamp_formatted="00:00",
                )
            ],
            full_transcript_text="Hello lecture",
            fetched_at=now,
        )

        response = self.client.post(
            "/api/youtube/process",
            json={
                "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "generate_ai_notes": False,
            },
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("transcript", data)
        self.assertIsNone(data["ai_notes"])
        self.assertIn("was not requested", data["ai_status_message"])

    @patch("backend.app.routers.youtube.youtube_service.fetch_video_transcript")
    def test_process_endpoint_graceful_missing_ai_key(self, mock_fetch):
        now = datetime.now(timezone.utc)
        mock_fetch.return_value = YouTubeTranscriptResponse(
            video_id="dQw4w9WgXcQ",
            video_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            total_snippets=1,
            total_words=4,
            total_duration_seconds=5.0,
            duration_formatted="5s",
            snippets=[
                TranscriptSnippet(
                    text="Hello lecture",
                    start=0.0,
                    duration=5.0,
                    timestamp_formatted="00:00",
                )
            ],
            full_transcript_text="Hello lecture",
            fetched_at=now,
        )

        # Calling process with generate_ai_notes=True when no key is set should succeed gracefully
        response = self.client.post(
            "/api/youtube/process",
            json={
                "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "generate_ai_notes": True,
            },
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("transcript", data)
        # In development without an API key, ai_notes is null and ai_status_message provides setup guide
        if data["ai_notes"] is None:
            self.assertIn("AI generation is currently disabled", data["ai_status_message"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
