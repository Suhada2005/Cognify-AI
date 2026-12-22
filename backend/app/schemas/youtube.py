from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class TranscriptSnippet(BaseModel):
    text: str = Field(..., description="Caption text segment")
    start: float = Field(..., description="Start offset in seconds")
    duration: float = Field(..., description="Duration of caption in seconds")
    timestamp_formatted: str = Field(..., description="Formatted timestamp (e.g., 04:15)")


class YouTubeProcessRequest(BaseModel):
    url: str = Field(..., description="YouTube video URL (e.g. https://www.youtube.com/watch?v=...)")
    generate_ai_notes: bool = Field(default=True, description="Whether to generate AI notes if LLM key is configured")


class YouTubeTranscriptResponse(BaseModel):
    video_id: str = Field(..., description="Extracted 11-character YouTube video ID")
    video_url: str = Field(..., description="Canonical YouTube video URL")
    total_snippets: int = Field(..., description="Number of caption segments")
    total_words: int = Field(..., description="Total word count in transcript")
    total_duration_seconds: float = Field(..., description="Total duration of transcript in seconds")
    duration_formatted: str = Field(..., description="Human-readable duration (e.g., 48m 15s)")
    snippets: List[TranscriptSnippet] = Field(..., description="Chronological caption snippets with timestamps")
    full_transcript_text: str = Field(..., description="Complete combined transcript text")
    fetched_at: datetime = Field(..., description="Timestamp when transcript was ingested")


class VideoChapter(BaseModel):
    timestamp: str = Field(..., description="Timestamp in MM:SS or HH:MM:SS format")
    title: str = Field(..., description="Chapter topic or section name")


class VideoDefinition(BaseModel):
    term: str = Field(..., description="Technical concept or vocabulary item")
    definition: str = Field(..., description="Definition explained in video")
    timestamp: Optional[str] = Field(default=None, description="Timestamp where term was introduced")


class YouTubeAINotesResponse(BaseModel):
    video_id: str = Field(..., description="YouTube video ID")
    video_url: str = Field(..., description="YouTube video URL")
    concise_summary: str = Field(..., description="Executive summary of the lecture video")
    key_concepts: List[str] = Field(..., description="Primary educational concepts discussed")
    important_definitions: List[VideoDefinition] = Field(default_factory=list, description="Key definitions with timestamps")
    important_takeaways: List[str] = Field(..., description="High-yield educational takeaways with timestamps")
    structured_notes_markdown: str = Field(..., description="Full structured Markdown notes with timestamp citations")
    timestamped_chapters: List[VideoChapter] = Field(default_factory=list, description="Timestamped outline of lecture chapters")
    model_used: str = Field(..., description="LLM model used for generation")
    generated_at: datetime = Field(..., description="Timestamp of generation")


class YouTubeFullProcessResponse(BaseModel):
    transcript: YouTubeTranscriptResponse = Field(..., description="Actual retrieved raw transcript with timestamps")
    ai_notes: Optional[YouTubeAINotesResponse] = Field(
        default=None,
        description="AI-generated summary and structured notes (null if AI key not configured)",
    )
    ai_status_message: Optional[str] = Field(
        default=None,
        description="Informative message regarding AI generation or setup guide if key is not configured",
    )
