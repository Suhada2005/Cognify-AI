from abc import ABC, abstractmethod
from typing import List, Dict, Any
from backend.app.schemas.document import ExtractedPage
from backend.app.schemas.ai import DocumentSummaryResponse, StudyNotesResponse, AIChatResponse
from backend.app.schemas.youtube import TranscriptSnippet, YouTubeAINotesResponse
from backend.app.schemas.quiz import QuizQuestion


class BaseLLMService(ABC):
    """
    Abstract interface for provider-independent LLM operations.
    Enables swapping between OpenAI, Gemini, Local models, etc. without modifying caller code.
    """

    @abstractmethod
    async def generate_summary(
        self,
        document_id: str,
        document_title: str,
        pages: List[ExtractedPage],
    ) -> DocumentSummaryResponse:
        """Generate executive summary, concepts, definitions, and conclusions grounded in document text."""
        pass

    @abstractmethod
    async def generate_study_notes(
        self,
        document_id: str,
        document_title: str,
        pages: List[ExtractedPage],
    ) -> StudyNotesResponse:
        """Generate structured modular study notes with headings, takeaways, and page citations."""
        pass

    @abstractmethod
    async def generate_youtube_notes(
        self,
        video_id: str,
        video_url: str,
        snippets: List[TranscriptSnippet],
    ) -> YouTubeAINotesResponse:
        """Generate structured video notes, summary, key concepts, definitions, and chapters from transcript snippets."""
        pass

    @abstractmethod
    async def generate_quiz_questions(
        self,
        source_title: str,
        source_type: str,
        content_text: str,
        question_count: int,
        difficulty: str,
    ) -> List[QuizQuestion]:
        """Generate multiple choice questions grounded strictly in the source text."""
        pass

    @abstractmethod
    async def generate_flashcards(
        self,
        source_title: str,
        source_type: str,
        content_text: str,
        card_count: int,
    ) -> List[Dict[str, str]]:
        """Generate prompt and answer flashcards from source material."""
        pass

    @abstractmethod
    async def chat_with_document(
        self,
        document_title: str,
        pages: List[ExtractedPage],
        user_message: str,
        history: List[Dict[str, str]],
    ) -> AIChatResponse:
        """Answer a student question strictly grounded in the provided document pages with citations."""
        pass

    def format_pages_text(self, pages: List[ExtractedPage], max_chars: int = 50000) -> str:
        """
        Format extracted pages with clear page delimiter tags so LLM preserves page citations.
        Applies sensible truncation if document exceeds token safety bounds.
        """
        chunks = []
        current_chars = 0

        for p in pages:
            if not p.text.strip():
                continue
            chunk = f"--- [Page {p.page_number}] ---\n{p.text.strip()}\n"
            if current_chars + len(chunk) > max_chars:
                chunks.append(f"\n[Document text truncated at {max_chars} characters for model context limits]\n")
                break
            chunks.append(chunk)
            current_chars += len(chunk)

        return "\n".join(chunks)

    def format_transcript_snippets(self, snippets: List[TranscriptSnippet], max_chars: int = 50000) -> str:
        """
        Format timestamped transcript snippets for LLM prompting.
        Preserves timestamp markers like [02:45] for accurate citations.
        """
        lines = []
        current_len = 0
        for s in snippets:
            line = f"[{s.timestamp_formatted}] {s.text}"
            if current_len + len(line) > max_chars:
                lines.append(f"\n[Transcript truncated at {max_chars} characters for prompt context limits]")
                break
            lines.append(line)
            current_len += len(line) + 1
        return "\n".join(lines)

