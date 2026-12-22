import re
from datetime import datetime, timezone
from typing import List, Tuple
from urllib.parse import parse_qs, urlparse

from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    CouldNotRetrieveTranscript,
    IpBlocked,
    NoTranscriptFound,
    RequestBlocked,
    TranscriptsDisabled,
    VideoUnavailable,
    VideoUnplayable,
    YouTubeTranscriptApiException,
)

from backend.app.schemas.youtube import TranscriptSnippet, YouTubeTranscriptResponse


class YouTubeServiceException(Exception):
    """Base exception for YouTube operations."""
    pass


class YouTubeInvalidUrlError(YouTubeServiceException):
    """Raised when URL is malformed or not from a supported YouTube domain."""
    pass


class YouTubeTranscriptsDisabledError(YouTubeServiceException):
    """Raised when the video creator or YouTube has disabled captions."""
    pass


class YouTubeNoTranscriptFoundError(YouTubeServiceException):
    """Raised when no subtitles or captions are available for the video."""
    pass


class YouTubeVideoUnavailableError(YouTubeServiceException):
    """Raised when the video is private, removed, age-restricted, or cannot be accessed."""
    pass


class YouTubeRateLimitError(YouTubeServiceException):
    """Raised when YouTube temporarily rate limits caption requests."""
    pass


class YouTubeNetworkError(YouTubeServiceException):
    """Raised when a network or connection timeout occurs while contacting YouTube."""
    pass


SUPPORTED_DOMAINS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtu.be",
}

VIDEO_ID_REGEX = re.compile(r"^[0-9A-Za-z_-]{11}$")


def format_seconds_to_timestamp(seconds: float) -> str:
    """Format seconds into MM:SS or HH:MM:SS."""
    sec = max(0, int(seconds))
    hours = sec // 3600
    minutes = (sec % 3600) // 60
    remaining_sec = sec % 60
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{remaining_sec:02d}"
    return f"{minutes:02d}:{remaining_sec:02d}"


def format_duration_readable(seconds: float) -> str:
    """Format total seconds into human-readable duration (e.g. '14m 32s' or '1h 05m 12s')."""
    sec = max(0, int(seconds))
    hours = sec // 3600
    minutes = (sec % 3600) // 60
    remaining_sec = sec % 60
    if hours > 0:
        return f"{hours}h {minutes:02d}m {remaining_sec:02d}s"
    if minutes > 0:
        return f"{minutes}m {remaining_sec:02d}s"
    return f"{remaining_sec}s"


def extract_youtube_video_id(url_or_id: str) -> str:
    """
    Validates a YouTube URL or 11-char video ID and returns the canonical video ID.
    Rejects unsupported domains and malformed URLs.
    """
    clean_input = url_or_id.strip()
    if not clean_input:
        raise YouTubeInvalidUrlError("Please provide a valid YouTube URL.")

    # Check if raw 11-character video ID was passed directly
    if VIDEO_ID_REGEX.match(clean_input):
        return clean_input

    # Ensure URL protocol scheme for robust parsing
    parsed_candidate = clean_input
    if not (parsed_candidate.startswith("http://") or parsed_candidate.startswith("https://")):
        parsed_candidate = "https://" + parsed_candidate

    parsed = urlparse(parsed_candidate)
    hostname = (parsed.hostname or "").lower()

    if not hostname:
        raise YouTubeInvalidUrlError("Malformed URL: Missing hostname.")

    is_supported = any(
        hostname == domain or hostname.endswith("." + domain)
        for domain in ["youtube.com", "youtu.be"]
    )
    if not is_supported:
        raise YouTubeInvalidUrlError(
            f"Unsupported domain '{hostname}'. Cognify AI only supports standard YouTube URLs "
            f"(youtube.com, youtu.be, m.youtube.com)."
        )

    video_id = None
    if hostname == "youtu.be" or hostname.endswith(".youtu.be"):
        path_parts = parsed.path.strip("/").split("/")
        if path_parts and path_parts[0]:
            video_id = path_parts[0]
    else:
        # Standard youtube.com domain
        if parsed.path == "/watch":
            query_params = parse_qs(parsed.query)
            v_list = query_params.get("v")
            if v_list and len(v_list) > 0:
                video_id = v_list[0]
        else:
            match = re.search(r"/(?:embed|v|shorts|live)/([0-9A-Za-z_-]{11})", parsed.path)
            if match:
                video_id = match.group(1)
            else:
                query_params = parse_qs(parsed.query)
                v_list = query_params.get("v")
                if v_list and len(v_list) > 0:
                    video_id = v_list[0]

    if not video_id or not VIDEO_ID_REGEX.match(video_id):
        raise YouTubeInvalidUrlError(
            "Could not find a valid 11-character video ID in this YouTube URL. "
            "Example valid URL: https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        )

    return video_id


def get_canonical_youtube_url(video_id: str) -> str:
    """Returns canonical watch URL for a video ID."""
    return f"https://www.youtube.com/watch?v={video_id}"


class YouTubeTranscriptService:
    """Service for retrieving real captions/transcripts from YouTube without downloading video files."""

    def __init__(self):
        self.api = YouTubeTranscriptApi()

    def fetch_video_transcript(self, url_or_id: str) -> YouTubeTranscriptResponse:
        """
        Validates URL and fetches real caption data from YouTube.
        Raises specific user-friendly exceptions for error scenarios.
        """
        video_id = extract_youtube_video_id(url_or_id)
        canonical_url = get_canonical_youtube_url(video_id)

        try:
            raw_snippets = None

            # 1. First attempt: fetch directly using preferred English dialects
            try:
                fetched = self.api.fetch(
                    video_id,
                    languages=["en", "en-US", "en-GB", "en-CA", "en-AU"],
                    preserve_formatting=False,
                )
                raw_snippets = fetched.to_raw_data()
            except (NoTranscriptFound, YouTubeTranscriptApiException):
                # 2. Fallback attempt: inspect full transcript list for any available transcript
                try:
                    transcript_list = self.api.list(video_id)
                    # Check if there is an English transcript or any manual/generated transcript
                    available = list(transcript_list)
                    if not available:
                        raise YouTubeNoTranscriptFoundError(
                            "No transcript found: This video does not have any captions or subtitles."
                        )

                    # Look for first available transcript
                    selected_transcript = None
                    for t in available:
                        if t.language_code.startswith("en"):
                            selected_transcript = t
                            break

                    if not selected_transcript and available:
                        # Try translating first translatable transcript to english
                        first = available[0]
                        if first.is_translatable:
                            try:
                                selected_transcript = first.translate("en")
                            except Exception:
                                selected_transcript = first
                        else:
                            selected_transcript = first

                    if selected_transcript:
                        fetched = selected_transcript.fetch(preserve_formatting=False)
                        raw_snippets = fetched.to_raw_data()
                except (TranscriptsDisabled, VideoUnavailable, VideoUnplayable, IpBlocked, RequestBlocked):
                    raise
                except Exception as e:
                    raise YouTubeNoTranscriptFoundError(
                        f"No available captions found for video ({video_id}): {str(e)}"
                    )

            if not raw_snippets:
                raise YouTubeNoTranscriptFoundError(
                    "No captions could be retrieved for this video. The video has no available subtitles."
                )

            # Build strongly-typed snippets and transcript statistics
            snippets: List[TranscriptSnippet] = []
            text_parts: List[str] = []
            total_duration = 0.0

            for item in raw_snippets:
                text = (item.get("text") or "").strip()
                if not text:
                    continue
                start = float(item.get("start", 0.0))
                duration = float(item.get("duration", 0.0))
                if start + duration > total_duration:
                    total_duration = start + duration

                snippet = TranscriptSnippet(
                    text=text,
                    start=start,
                    duration=duration,
                    timestamp_formatted=format_seconds_to_timestamp(start),
                )
                snippets.append(snippet)
                text_parts.append(text)

            full_text = " ".join(text_parts)
            word_count = len(full_text.split())

            return YouTubeTranscriptResponse(
                video_id=video_id,
                video_url=canonical_url,
                total_snippets=len(snippets),
                total_words=word_count,
                total_duration_seconds=round(total_duration, 2),
                duration_formatted=format_duration_readable(total_duration),
                snippets=snippets,
                full_transcript_text=full_text,
                fetched_at=datetime.now(timezone.utc),
            )

        except TranscriptsDisabled:
            raise YouTubeTranscriptsDisabledError(
                "Subtitles/captions are disabled by the video owner for this YouTube video."
            )
        except NoTranscriptFound:
            raise YouTubeNoTranscriptFoundError(
                "No transcript was found for this video. The creator did not provide captions."
            )
        except VideoUnavailable:
            raise YouTubeVideoUnavailableError(
                "This YouTube video is unavailable, private, or has been removed."
            )
        except VideoUnplayable:
            raise YouTubeVideoUnavailableError(
                "This YouTube video is unplayable (it may be age-restricted or country-blocked)."
            )
        except (IpBlocked, RequestBlocked):
            raise YouTubeRateLimitError(
                "YouTube temporarily blocked or rate-limited caption requests from this server. Please try again shortly."
            )
        except CouldNotRetrieveTranscript as e:
            raise YouTubeServiceException(
                f"Could not retrieve transcript from YouTube: {str(e)}"
            )
        except (YouTubeInvalidUrlError, YouTubeServiceException):
            raise
        except Exception as e:
            raise YouTubeNetworkError(
                f"Network or service error while retrieving YouTube transcript: {str(e)}"
            )


youtube_service = YouTubeTranscriptService()
