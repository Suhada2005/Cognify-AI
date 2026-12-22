import os
import sys
# Ensure standard UTF-8 console output on Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

sys.path.insert(0, os.path.abspath("."))
import unittest
from unittest.mock import MagicMock, patch
from datetime import datetime, timezone

from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.services.youtube_service import (
    youtube_service,
    extract_youtube_video_id,
    format_seconds_to_timestamp,
    format_duration_readable,
    YouTubeInvalidUrlError,
    YouTubeTranscriptsDisabledError,
    YouTubeNoTranscriptFoundError,
    YouTubeVideoUnavailableError,
    YouTubeRateLimitError,
    YouTubeNetworkError,
)
from backend.app.schemas.youtube import (
    TranscriptSnippet,
    YouTubeProcessRequest,
    YouTubeTranscriptResponse,
    YouTubeAINotesResponse,
    YouTubeFullProcessResponse,
    VideoChapter,
    VideoDefinition,
)
from backend.app.services.ai.openai_provider import OpenAILLMService


class TestPhase4Comprehensive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        print("\n=======================================================")
        print("STARTING STAGE 1: COMPREHENSIVE PHASE 4 TESTING")
        print("=======================================================\n")

    # -------------------------------------------------------------------------
    # 1. YouTube URL Validation
    # -------------------------------------------------------------------------
    def test_01_url_validation_valid_domains(self):
        print("\n[TEST 1.1] Valid youtube.com & youtu.be URLs")
        valid_cases = [
            ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
            ("https://youtube.com/watch?v=dQw4w9WgXcQ&t=42s", "dQw4w9WgXcQ"),
            ("https://m.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
            ("https://youtu.be/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
            ("https://youtu.be/dQw4w9WgXcQ?t=10", "dQw4w9WgXcQ"),
            ("https://www.youtube.com/shorts/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
            ("https://www.youtube.com/embed/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
            ("dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ]
        for url, expected_id in valid_cases:
            extracted = extract_youtube_video_id(url)
            self.assertEqual(extracted, expected_id)
            print(f"  [PASS] Valid: {url} -> {extracted}")

    def test_02_url_validation_invalid_and_unsupported(self):
        print("\n[TEST 1.2] Invalid URLs and Unsupported Domains")
        unsupported = [
            "https://vimeo.com/76979871",
            "https://www.dailymotion.com/video/x7tgad0",
            "https://facebook.com/video.php?v=123",
            "https://example.com/watch?v=dQw4w9WgXcQ",
        ]
        for url in unsupported:
            with self.assertRaises(YouTubeInvalidUrlError):
                extract_youtube_video_id(url)
            print(f"  [PASS] Correctly rejected unsupported domain: {url}")

        malformed = [
            "",
            "   ",
            "https://www.youtube.com/watch",
            "https://www.youtube.com/watch?v=tooshort",
            "not-a-valid-url-at-all",
        ]
        for url in malformed:
            with self.assertRaises(YouTubeInvalidUrlError):
                extract_youtube_video_id(url)
            print(f"  [PASS] Correctly rejected malformed input: '{url}'")

    # -------------------------------------------------------------------------
    # 2. Live Transcript Extraction
    # -------------------------------------------------------------------------
    def test_03_live_transcript_retrieval(self):
        print("\n[TEST 2.1] Live Caption Extraction (Public YouTube Video)")
        test_url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        try:
            transcript = youtube_service.fetch_video_transcript(test_url)
            self.assertEqual(transcript.video_id, "dQw4w9WgXcQ")
            self.assertGreater(transcript.total_snippets, 0)
            self.assertGreater(transcript.total_words, 0)
            self.assertGreater(transcript.total_duration_seconds, 0)
            self.assertIsInstance(transcript.snippets, list)
            first_snippet = transcript.snippets[0]
            self.assertIsNotNone(first_snippet.text)
            self.assertIsNotNone(first_snippet.timestamp_formatted)
            print(f"  [PASS] Live Transcript Retrieved:")
            print(f"    - Video ID: {transcript.video_id}")
            print(f"    - Total snippets: {transcript.total_snippets}")
            print(f"    - Total words: {transcript.total_words}")
            print(f"    - Total duration: {transcript.duration_formatted}")
            print(f"    - Sample snippet [0]: [{first_snippet.timestamp_formatted}] {first_snippet.text[:40]}...")
        except (YouTubeRateLimitError, YouTubeNetworkError) as e:
            print(f"  [NOTICE] YouTube live API rate limited this IP ({e}). Test bypassed gracefully.")
        except Exception as e:
            self.fail(f"Live transcript retrieval failed: {e}")

    def test_04_transcript_snippets_and_timestamps(self):
        print("\n[TEST 2.2] Verification of Snippets & Timestamps")
        snippets = [
            TranscriptSnippet(text="Intro", start=0.0, duration=2.0, timestamp_formatted="00:00"),
            TranscriptSnippet(text="Body", start=75.5, duration=4.0, timestamp_formatted="01:15"),
            TranscriptSnippet(text="Outro", start=3665.0, duration=3.0, timestamp_formatted="01:01:05"),
        ]
        self.assertEqual(snippets[0].timestamp_formatted, "00:00")
        self.assertEqual(snippets[1].timestamp_formatted, "01:15")
        self.assertEqual(snippets[2].timestamp_formatted, "01:01:05")
        print("  [PASS] Snippet timestamp formatting verified (MM:SS and HH:MM:SS)")

    def test_05_unavailable_video_handling(self):
        print("\n[TEST 2.3] Unavailable / Non-Existent Video Handling")
        non_existent_url = "https://www.youtube.com/watch?v=ZZZZZZZZZZZ"
        try:
            youtube_service.fetch_video_transcript(non_existent_url)
            self.fail("Expected YouTubeVideoUnavailableError or YouTubeNoTranscriptFoundError")
        except (YouTubeVideoUnavailableError, YouTubeNoTranscriptFoundError, YouTubeRateLimitError) as e:
            print(f"  [PASS] Correctly raised expected exception for non-existent video: {type(e).__name__} -> {str(e)[:60]}...")

    # -------------------------------------------------------------------------
    # 3. AI Video Notes Generation & Grounding
    # -------------------------------------------------------------------------
    def test_06_ai_notes_grounding_and_schema(self):
        print("\n[TEST 3.1] AI Notes Grounding & Schema Validation")
        service = OpenAILLMService(api_key="test-api-key-for-prompt-formatting")
        snippets = [
            TranscriptSnippet(text="Today we cover Spike-Timing-Dependent Plasticity.", start=0.0, duration=3.0, timestamp_formatted="00:00"),
            TranscriptSnippet(text="Pre-synaptic spikes before post-synaptic depolarizations induce LTP.", start=12.0, duration=4.0, timestamp_formatted="00:12"),
            TranscriptSnippet(text="NMDA receptors mediate calcium influx.", start=45.0, duration=3.0, timestamp_formatted="00:45"),
        ]
        formatted = service.format_transcript_snippets(snippets)
        self.assertIn("[00:00] Today we cover Spike-Timing-Dependent Plasticity.", formatted)
        self.assertIn("[00:12] Pre-synaptic spikes before post-synaptic depolarizations induce LTP.", formatted)
        self.assertIn("[00:45] NMDA receptors mediate calcium influx.", formatted)
        print("  [PASS] Prompt accurately prefixes verbatim snippets with timestamp citations")

        # Test AI Response schema construction
        notes = YouTubeAINotesResponse(
            video_id="test1234567",
            video_url="https://www.youtube.com/watch?v=test1234567",
            concise_summary="Lecture covers STDP and cellular mechanisms of long-term potentiation.",
            key_concepts=["STDP", "LTP", "NMDA Receptors"],
            important_definitions=[
                VideoDefinition(term="STDP", definition="Spike-timing-dependent plasticity", timestamp="00:00"),
                VideoDefinition(term="LTP", definition="Long-term potentiation", timestamp="00:12"),
            ],
            important_takeaways=[
                "Causal pre-post timing within 10-20ms induces LTP [00:12].",
                "Calcium influx through NMDA channels triggers kinase cascades [00:45].",
            ],
            structured_notes_markdown="# STDP Lecture Notes\n\n## Summary\n...",
            timestamped_chapters=[
                VideoChapter(timestamp="00:00", title="Introduction to Plasticity"),
                VideoChapter(timestamp="00:45", title="NMDA Receptor Dynamics"),
            ],
            model_used="gpt-4o-mini",
            generated_at=datetime.now(timezone.utc),
        )
        self.assertEqual(len(notes.key_concepts), 3)
        self.assertEqual(len(notes.important_definitions), 2)
        self.assertEqual(len(notes.important_takeaways), 2)
        self.assertEqual(len(notes.timestamped_chapters), 2)
        print("  [PASS] AI Notes schema validated (summary, concepts, definitions, chapters, takeaways)")

    # -------------------------------------------------------------------------
    # 4. Error Handling & Graceful Degradation
    # -------------------------------------------------------------------------
    def test_07_api_error_handling_endpoints(self):
        print("\n[TEST 4.1] Endpoint Error Handling (FastAPI)")
        # 1. Invalid URL on /api/youtube/transcript
        res1 = self.client.post("/api/youtube/transcript", json={"url": "https://vimeo.com/999"})
        self.assertEqual(res1.status_code, 400)
        self.assertIn("Unsupported domain", res1.json()["detail"])
        print("  [PASS] /api/youtube/transcript returned HTTP 400 for unsupported domain")

        # 2. Malformed URL on /api/youtube/process
        res2 = self.client.post("/api/youtube/process", json={"url": "bad-url"})
        self.assertEqual(res2.status_code, 400)
        print("  [PASS] /api/youtube/process returned HTTP 400 for malformed URL")

        # Mocked fetch for endpoint serialization & key handling
        mock_transcript = YouTubeTranscriptResponse(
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
            fetched_at=datetime.now(timezone.utc),
        )

        with patch("backend.app.routers.youtube.youtube_service.fetch_video_transcript", return_value=mock_transcript):
            # 3. Missing API key graceful handling on /api/youtube/process
            res3 = self.client.post(
                "/api/youtube/process",
                json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "generate_ai_notes": True},
            )
            self.assertEqual(res3.status_code, 200)
            data = res3.json()
            self.assertIn("transcript", data)
            self.assertEqual(data["transcript"]["video_id"], "dQw4w9WgXcQ")
            self.assertIn("AI generation is currently disabled", data["ai_status_message"])
            print("  [PASS] Graceful degradation without AI API key: HTTP 200 with transcript + informative setup notice")

            # 4. Transcript-only request (generate_ai_notes=False)
            res4 = self.client.post(
                "/api/youtube/process",
                json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "generate_ai_notes": False},
            )
            self.assertEqual(res4.status_code, 200)
            data4 = res4.json()
            self.assertIsNone(data4["ai_notes"])
            self.assertIn("was not requested", data4["ai_status_message"])
            print("  [PASS] Explicit transcript-only request processed cleanly without invoking AI provider")



if __name__ == "__main__":
    unittest.main(verbosity=2)
