import asyncio
import json
import logging
import random
import time
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
import openai
from backend.app.config import settings
from backend.app.schemas.document import ExtractedPage
from backend.app.schemas.ai import (
    DocumentSummaryResponse,
    StudyNotesResponse,
    StudyNoteSection,
    DefinitionItem,
    AIChatCitation,
    AIChatResponse,
)
from backend.app.schemas.youtube import (
    TranscriptSnippet,
    YouTubeAINotesResponse,
    VideoDefinition,
    VideoChapter,
)
from backend.app.schemas.quiz import QuizQuestion
from backend.app.services.ai.base import BaseLLMService
from backend.app.services.ai.exceptions import (
    AIConfigurationError,
    AIRateLimitError,
    AITimeoutError,
    AIServiceError,
)

logger = logging.getLogger(__name__)

_MAX_TRANSIENT_ATTEMPTS = 3
_BASE_RETRY_DELAY_SECONDS = 1.0
_MAX_RETRY_DELAY_SECONDS = 15.0
_RETRYABLE_STATUS_CODES = {502, 503, 504}


class OpenAILLMService(BaseLLMService):
    """
    OpenAI-compatible LLM service implementation.
    Supports OpenAI, OpenRouter, Groq, Ollama, and any OpenAI API-compatible provider.
    """

    def __init__(
        self,
        api_key: str,
        base_url: str | None = None,
        model: str | None = None,
        provider_name: str = "openai",
        env_var_name: str = "OPENAI_API_KEY",
    ):
        self.provider_name = provider_name
        self.env_var_name = env_var_name
        if not api_key or not api_key.strip():
            raise AIConfigurationError(
                message=f"{provider_name.title()} API key is missing. Set {env_var_name} in backend/.env to enable AI features.",
                provider=provider_name,
                env_var=env_var_name,
            )
        self.api_key = api_key
        self.base_url = base_url
        self.model = model or settings.OPENAI_MODEL
        self.client = openai.AsyncOpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
            timeout=openai.Timeout(60.0, connect=10.0),
            max_retries=0,
        )

    def _safe_error_summary(self, exc: Exception) -> str:
        """Returns a safe exception/cause summary without exposing API keys or prompts."""
        cause = getattr(exc, "__cause__", None) or getattr(exc, "__context__", None)
        exc_name = type(exc).__name__
        if cause is not None and cause is not exc:
            cause_name = type(cause).__name__
            cause_msg = str(cause).strip()
            if self.api_key:
                cause_msg = cause_msg.replace(self.api_key, "[REDACTED]")
            if len(cause_msg) > 160:
                cause_msg = cause_msg[:157] + "..."
            return f"{exc_name} <- {cause_name}: {cause_msg}" if cause_msg else f"{exc_name} <- {cause_name}"
        msg = str(exc).strip()
        if self.api_key:
            msg = msg.replace(self.api_key, "[REDACTED]")
        if len(msg) > 160:
            msg = msg[:157] + "..."
        return f"{exc_name}: {msg}" if msg else exc_name

    @staticmethod
    def _extract_retry_after_seconds(exc: Exception) -> Optional[float]:
        response = getattr(exc, "response", None)
        if response is None:
            return None
        raw = response.headers.get("retry-after")
        if not raw:
            return None
        try:
            parsed = float(raw.strip())
            return parsed if parsed > 0 else None
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _compute_retry_delay(attempt: int, retry_after: Optional[float]) -> float:
        backoff = _BASE_RETRY_DELAY_SECONDS * (2 ** (attempt - 1))
        jitter = random.uniform(0.0, 0.5)
        delay = backoff + jitter
        if retry_after is not None:
            delay = max(delay, retry_after)
        return min(delay, _MAX_RETRY_DELAY_SECONDS)

    async def _execute_chat_completion(self, system_prompt: str, user_prompt: str) -> Dict[str, Any]:
        for attempt in range(1, _MAX_TRANSIENT_ATTEMPTS + 1):
            attempt_start = time.monotonic()
            try:
                response = await self.client.chat.completions.create(
                    model=self.model,
                    response_format={"type": "json_object"},
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=0.2,
                    timeout=openai.Timeout(60.0, connect=10.0),
                )
                raw_content = response.choices[0].message.content or "{}"
                return json.loads(raw_content)
            except openai.RateLimitError as e:
                elapsed = time.monotonic() - attempt_start
                retry_after = self._extract_retry_after_seconds(e)
                retry_hint = f" Retry after {int(retry_after) if retry_after.is_integer() else retry_after}s." if retry_after else ""
                logger.warning(
                    "LLM rate limit/quota error: provider=%s model=%s attempt=%d/%d elapsed=%.2fs status=429 retry_after=%s",
                    self.provider_name,
                    self.model,
                    attempt,
                    _MAX_TRANSIENT_ATTEMPTS,
                    elapsed,
                    retry_after,
                )
                raise AIRateLimitError(
                    f"Quota or rate limit exceeded for {self.provider_name.title()} ({self.model}).{retry_hint} Please wait and retry or switch providers in Settings."
                )
            except (openai.AuthenticationError, openai.PermissionDeniedError) as e:
                elapsed = time.monotonic() - attempt_start
                status_code = getattr(e, "status_code", None)
                logger.warning(
                    "LLM authentication/permission error: provider=%s model=%s attempt=%d/%d elapsed=%.2fs status=%s",
                    self.provider_name,
                    self.model,
                    attempt,
                    _MAX_TRANSIENT_ATTEMPTS,
                    elapsed,
                    status_code,
                )
                raise AIConfigurationError(
                    message=f"Invalid or unauthorized API key for {self.provider_name.title()}. Please verify {self.env_var_name} in backend/.env.",
                    provider=self.provider_name,
                    env_var=self.env_var_name,
                )
            except openai.NotFoundError:
                elapsed = time.monotonic() - attempt_start
                model_env = "GEMINI_MODEL" if self.provider_name == "gemini" else "OPENAI_MODEL"
                logger.warning(
                    "LLM model not found: provider=%s model=%s attempt=%d/%d elapsed=%.2fs status=404",
                    self.provider_name,
                    self.model,
                    attempt,
                    _MAX_TRANSIENT_ATTEMPTS,
                    elapsed,
                )
                raise AIServiceError(
                    f"Model '{self.model}' was not found or is unsupported for {self.provider_name.title()} (404). Check {model_env} in backend/.env.",
                    status_code=404,
                )
            except openai.BadRequestError as e:
                elapsed = time.monotonic() - attempt_start
                err_msg = str(e)
                if "API key" in err_msg or "API_KEY_INVALID" in err_msg:
                    raise AIConfigurationError(
                        message=f"Invalid or unauthorized API key for {self.provider_name.title()}. Please verify {self.env_var_name} in backend/.env.",
                        provider=self.provider_name,
                        env_var=self.env_var_name,
                    )
                logger.warning(
                    "LLM bad request: provider=%s model=%s attempt=%d/%d elapsed=%.2fs status=400",
                    self.provider_name,
                    self.model,
                    attempt,
                    _MAX_TRANSIENT_ATTEMPTS,
                    elapsed,
                )
                raise AIServiceError(
                    f"Invalid request to {self.provider_name.title()} ({self.model}): {e.message if hasattr(e, 'message') else 'Bad request'}.",
                    status_code=400,
                )
            except openai.APITimeoutError as e:
                elapsed = time.monotonic() - attempt_start
                safe_summary = self._safe_error_summary(e)
                if attempt < _MAX_TRANSIENT_ATTEMPTS:
                    delay = self._compute_retry_delay(attempt, self._extract_retry_after_seconds(e))
                    logger.warning(
                        "LLM request timed out: provider=%s model=%s attempt=%d/%d elapsed=%.2fs error=%s retrying_in=%.2fs",
                        self.provider_name,
                        self.model,
                        attempt,
                        _MAX_TRANSIENT_ATTEMPTS,
                        elapsed,
                        safe_summary,
                        delay,
                    )
                    await asyncio.sleep(delay)
                    continue
                logger.warning(
                    "LLM request timed out after retries: provider=%s model=%s attempts=%d elapsed=%.2fs error=%s",
                    self.provider_name,
                    self.model,
                    _MAX_TRANSIENT_ATTEMPTS,
                    elapsed,
                    safe_summary,
                )
                raise AITimeoutError(
                    f"{self.provider_name.title()} ({self.model}) request timed out after {_MAX_TRANSIENT_ATTEMPTS} attempts. Please retry."
                )
            except openai.APIConnectionError as e:
                elapsed = time.monotonic() - attempt_start
                safe_summary = self._safe_error_summary(e)
                if attempt < _MAX_TRANSIENT_ATTEMPTS:
                    delay = self._compute_retry_delay(attempt, self._extract_retry_after_seconds(e))
                    logger.warning(
                        "LLM connection error: provider=%s model=%s attempt=%d/%d elapsed=%.2fs error=%s retrying_in=%.2fs",
                        self.provider_name,
                        self.model,
                        attempt,
                        _MAX_TRANSIENT_ATTEMPTS,
                        elapsed,
                        safe_summary,
                        delay,
                    )
                    await asyncio.sleep(delay)
                    continue
                logger.warning(
                    "LLM connection error exhausted retries: provider=%s model=%s attempts=%d elapsed=%.2fs error=%s",
                    self.provider_name,
                    self.model,
                    _MAX_TRANSIENT_ATTEMPTS,
                    elapsed,
                    safe_summary,
                )
                raise AIServiceError(
                    f"Failed to connect to {self.provider_name.title()} API ({self.model}) after {_MAX_TRANSIENT_ATTEMPTS} attempts ({safe_summary}). Please retry.",
                    status_code=503,
                )
            except openai.APIStatusError as e:
                elapsed = time.monotonic() - attempt_start
                upstream_code = getattr(e, "status_code", 502) or 502
                safe_summary = self._safe_error_summary(e)
                if upstream_code in _RETRYABLE_STATUS_CODES and attempt < _MAX_TRANSIENT_ATTEMPTS:
                    retry_after = self._extract_retry_after_seconds(e)
                    delay = self._compute_retry_delay(attempt, retry_after)
                    logger.warning(
                        "LLM transient HTTP %s: provider=%s model=%s attempt=%d/%d elapsed=%.2fs retry_after=%s error=%s retrying_in=%.2fs",
                        upstream_code,
                        self.provider_name,
                        self.model,
                        attempt,
                        _MAX_TRANSIENT_ATTEMPTS,
                        elapsed,
                        retry_after,
                        safe_summary,
                        delay,
                    )
                    await asyncio.sleep(delay)
                    continue
                logger.warning(
                    "LLM upstream HTTP error: provider=%s model=%s status=%s attempts=%d elapsed=%.2fs error=%s",
                    self.provider_name,
                    self.model,
                    upstream_code,
                    attempt,
                    elapsed,
                    safe_summary,
                )
                if upstream_code == 503:
                    raise AIServiceError(
                        f"{self.provider_name.title()} ({self.model}) is temporarily overloaded (HTTP 503) after {attempt} attempts. Please retry shortly.",
                        status_code=503,
                    )
                raise AIServiceError(
                    f"{self.provider_name.title()} ({self.model}) returned HTTP {upstream_code}.",
                    status_code=upstream_code,
                )
            except json.JSONDecodeError:
                raise AIServiceError(f"{self.provider_name.title()} produced an unparseable JSON response. Please retry.")
            except Exception as e:
                elapsed = time.monotonic() - attempt_start
                logger.warning(
                    "LLM unexpected error: provider=%s model=%s attempt=%d/%d elapsed=%.2fs error=%s",
                    self.provider_name,
                    self.model,
                    attempt,
                    _MAX_TRANSIENT_ATTEMPTS,
                    elapsed,
                    type(e).__name__,
                )
                raise AIServiceError(f"{self.provider_name.title()} generation failed: {type(e).__name__}")

    async def generate_summary(
        self,
        document_id: str,
        document_title: str,
        pages: List[ExtractedPage],
    ) -> DocumentSummaryResponse:
        formatted_text = self.format_pages_text(pages)
        if not formatted_text.strip():
            raise AIServiceError("Cannot generate summary: extracted document text is empty.")

        system_prompt = (
            "You are Cognify AI, an expert academic synthesizer. Analyze the provided study document text, "
            "which includes page numbers tagged as '--- [Page X] ---'.\n"
            "Produce an accurate, grounded, non-hallucinatory summary strictly based on the text.\n\n"
            "Return valid JSON matching this schema:\n"
            "{\n"
            '  "main_topic": "string (central theme or thesis)",\n'
            '  "overview": "string (detailed synthesis of the document)",\n'
            '  "important_concepts": ["concept 1", "concept 2", ...],\n'
            '  "key_points": ["point 1 (mention page citation like [Page 2])", ...],\n'
            '  "important_definitions": [\n'
            '     {"term": "technical term", "definition": "concise definition", "page_reference": 1}\n'
            "  ],\n"
            '  "concise_conclusion": "string (closing takeaway)",\n'
            '  "referenced_pages": [1, 2, ...]\n'
            "}"
        )

        user_prompt = f"Document Title: {document_title}\n\nDocument Text:\n{formatted_text}"
        data = await self._execute_chat_completion(system_prompt, user_prompt)

        definitions = [
            DefinitionItem(
                term=d.get("term", ""),
                definition=d.get("definition", ""),
                page_reference=d.get("page_reference"),
            )
            for d in data.get("important_definitions", [])
        ]

        referenced_pages = data.get("referenced_pages") or [p.page_number for p in pages if p.text.strip()]

        return DocumentSummaryResponse(
            document_id=document_id,
            document_title=document_title,
            main_topic=data.get("main_topic") or f"Analysis of {document_title}",
            overview=data.get("overview") or "",
            important_concepts=data.get("important_concepts") or [],
            key_points=data.get("key_points") or [],
            important_definitions=definitions,
            concise_conclusion=data.get("concise_conclusion") or "",
            referenced_pages=referenced_pages,
            model_used=self.model,
            generated_at=datetime.utcnow(),
        )

    async def generate_study_notes(
        self,
        document_id: str,
        document_title: str,
        pages: List[ExtractedPage],
    ) -> StudyNotesResponse:
        formatted_text = self.format_pages_text(pages)
        if not formatted_text.strip():
            raise AIServiceError("Cannot generate notes: extracted document text is empty.")

        system_prompt = (
            "You are Cognify AI, an expert educational curriculum designer. Create structured, exam-ready "
            "study notes from the provided text, preserving page citations ('[Page X]').\n\n"
            "Return valid JSON matching this schema:\n"
            "{\n"
            '  "sections": [\n'
            "     {\n"
            '       "heading": "Section Heading",\n'
            '       "bullet_points": ["Bullet 1 with citation [Page X]", "Bullet 2..."],\n'
            '       "page_references": [1, 2],\n'
            '       "key_takeaway": "Key exam insight"\n'
            "     }\n"
            "  ],\n"
            '  "formatted_notes_markdown": "Full markdown document with # Title, ## Headings, - Bullets, **Bold Terms**, and [Page X] citations.",\n'
            '  "referenced_pages": [1, 2, ...]\n'
            "}"
        )

        user_prompt = f"Document Title: {document_title}\n\nDocument Text:\n{formatted_text}"
        data = await self._execute_chat_completion(system_prompt, user_prompt)

        sections = [
            StudyNoteSection(
                heading=s.get("heading", "Key Concept"),
                bullet_points=s.get("bullet_points", []),
                page_references=s.get("page_references", []),
                key_takeaway=s.get("key_takeaway"),
            )
            for s in data.get("sections", [])
        ]

        formatted_md = data.get("formatted_notes_markdown")
        if not formatted_md:
            md_lines = [f"# Study Notes: {document_title}\n"]
            for s in sections:
                md_lines.append(f"## {s.heading}")
                for b in s.bullet_points:
                    md_lines.append(f"- {b}")
                if s.key_takeaway:
                    md_lines.append(f"\n> **Exam Takeaway:** {s.key_takeaway}\n")
            formatted_md = "\n".join(md_lines)

        referenced_pages = data.get("referenced_pages") or [p.page_number for p in pages if p.text.strip()]

        return StudyNotesResponse(
            document_id=document_id,
            document_title=document_title,
            sections=sections,
            formatted_notes_markdown=formatted_md,
            referenced_pages=referenced_pages,
            model_used=self.model,
            generated_at=datetime.utcnow(),
        )

    def _chunk_snippets(
        self,
        snippets: List[TranscriptSnippet],
        max_chars: int = 25000,
    ) -> List[List[TranscriptSnippet]]:
        """Splits transcript snippets into safe token bounds while keeping snippet integrity."""
        chunks: List[List[TranscriptSnippet]] = []
        current_chunk: List[TranscriptSnippet] = []
        current_len = 0

        for s in snippets:
            line_len = len(s.timestamp_formatted) + len(s.text) + 4
            if current_len + line_len > max_chars and current_chunk:
                chunks.append(current_chunk)
                current_chunk = [s]
                current_len = line_len
            else:
                current_chunk.append(s)
                current_len += line_len

        if current_chunk:
            chunks.append(current_chunk)

        return chunks

    async def generate_youtube_notes(
        self,
        video_id: str,
        video_url: str,
        snippets: List[TranscriptSnippet],
    ) -> YouTubeAINotesResponse:
        """
        Generates comprehensive video notes, concise summary, key concepts,
        timestamped definitions, takeaways, and chapters from real transcript snippets.
        Safely chunks long transcripts when content exceeds context bounds.
        """
        if not snippets:
            raise AIServiceError("Cannot generate notes: video transcript has no captions.")

        total_transcript_chars = sum(len(s.text) for s in snippets)

        # Single-pass generation for normal length transcripts (<= 25,000 chars ~ 5,000 words)
        if total_transcript_chars <= 25000:
            formatted_transcript = self.format_transcript_snippets(snippets, max_chars=35000)
            system_prompt = (
                "You are Cognify AI, an expert academic synthesizer. Analyze the provided timestamped "
                "YouTube lecture transcript where each line is prefixed with its timestamp (e.g. [02:15]).\n"
                "Extract accurate, educational, non-hallucinatory notes strictly based on what was spoken.\n\n"
                "Return valid JSON matching this schema:\n"
                "{\n"
                '  "concise_summary": "string (clear 2-4 sentence executive summary of the lecture)",\n'
                '  "key_concepts": ["concept 1", "concept 2", ...],\n'
                '  "important_definitions": [\n'
                '     {"term": "term name", "definition": "definition explained in video", "timestamp": "MM:SS"}\n'
                "  ],\n"
                '  "important_takeaways": [\n'
                '     "Takeaway 1 with timestamp citation like [04:20]", ...\n'
                "  ],\n"
                '  "timestamped_chapters": [\n'
                '     {"timestamp": "00:00", "title": "Introduction & Topic Overview"},\n'
                '     {"timestamp": "04:15", "title": "Core Theory Discussion"}\n'
                "  ],\n"
                '  "structured_notes_markdown": "Full structured markdown notes with # Title, ## Chapter Headings with [MM:SS], - Bullet points with citations, and **Key Terms**."\n'
                "}"
            )
            user_prompt = f"Video URL: {video_url}\n\nTranscript Excerpt:\n{formatted_transcript}"
            data = await self._execute_chat_completion(system_prompt, user_prompt)
        else:
            # Multi-pass chunking for very long transcripts
            chunks = self._chunk_snippets(snippets, max_chars=22000)
            segment_summaries = []

            for idx, chunk in enumerate(chunks):
                chunk_time = f"[{chunk[0].timestamp_formatted} - {chunk[-1].timestamp_formatted}]"
                chunk_text = self.format_transcript_snippets(chunk, max_chars=24000)
                chunk_system = (
                    f"You are Cognify AI analyzing Section {idx + 1} of {len(chunks)} of a long lecture ({chunk_time}).\n"
                    "Extract key concepts, definitions with timestamps, and section summary points strictly from this part.\n\n"
                    "Return valid JSON matching:\n"
                    "{\n"
                    '  "section_summary": "string",\n'
                    '  "key_concepts": ["concept 1", ...],\n'
                    '  "definitions": [{"term": "...", "definition": "...", "timestamp": "MM:SS"}],\n'
                    '  "takeaways": ["takeaway with [timestamp]", ...],\n'
                    '  "chapter_title": "string"\n'
                    "}"
                )
                chunk_data = await self._execute_chat_completion(
                    chunk_system,
                    f"Transcript segment {chunk_time}:\n{chunk_text}",
                )
                segment_summaries.append({
                    "time": chunk_time,
                    "title": chunk_data.get("chapter_title") or f"Section {idx + 1} {chunk_time}",
                    "summary": chunk_data.get("section_summary", ""),
                    "concepts": chunk_data.get("key_concepts", []),
                    "definitions": chunk_data.get("definitions", []),
                    "takeaways": chunk_data.get("takeaways", []),
                })

            # Aggregation pass
            agg_system = (
                "You are Cognify AI. Synthesize the collected section notes of a long lecture into "
                "a unified, comprehensive study guide.\n\n"
                "Return valid JSON matching this schema:\n"
                "{\n"
                '  "concise_summary": "string (clear 2-4 sentence executive summary)",\n'
                '  "key_concepts": ["concept 1", "concept 2", ...],\n'
                '  "important_definitions": [\n'
                '     {"term": "term", "definition": "definition", "timestamp": "MM:SS"}\n'
                "  ],\n"
                '  "important_takeaways": ["takeaway with timestamp citation", ...],\n'
                '  "timestamped_chapters": [\n'
                '     {"timestamp": "00:00", "title": "Chapter title"}\n'
                "  ],\n"
                '  "structured_notes_markdown": "Full structured markdown notes with # Title, ## Chapter Headings with [MM:SS], - Bullets, and **Key Terms**."\n'
                "}"
            )
            agg_user = (
                f"Video URL: {video_url}\n\nSection Summaries:\n"
                f"{json.dumps(segment_summaries, indent=2)}"
            )
            data = await self._execute_chat_completion(agg_system, agg_user)

        # Build typed response objects
        definitions = [
            VideoDefinition(
                term=d.get("term", ""),
                definition=d.get("definition", ""),
                timestamp=d.get("timestamp"),
            )
            for d in data.get("important_definitions", [])
        ]

        chapters = [
            VideoChapter(
                timestamp=c.get("timestamp", "00:00"),
                title=c.get("title", "Lecture Topic"),
            )
            for c in data.get("timestamped_chapters", [])
        ]

        structured_md = data.get("structured_notes_markdown") or (
            f"# Video Study Notes ({video_id})\n\n"
            f"## Summary\n{data.get('concise_summary', '')}\n\n"
            f"## Key Takeaways\n" + "\n".join(f"- {t}" for t in data.get("important_takeaways", []))
        )

        return YouTubeAINotesResponse(
            video_id=video_id,
            video_url=video_url,
            concise_summary=data.get("concise_summary") or f"Summary of video lecture {video_id}",
            key_concepts=data.get("key_concepts") or [],
            important_definitions=definitions,
            important_takeaways=data.get("important_takeaways") or [],
            structured_notes_markdown=structured_md,
            timestamped_chapters=chapters,
            model_used=self.model,
            generated_at=datetime.utcnow(),
        )

    async def generate_quiz_questions(
        self,
        source_title: str,
        source_type: str,
        content_text: str,
        question_count: int = 5,
        difficulty: str = "Medium",
    ) -> List[QuizQuestion]:
        """
        Generates multiple-choice quiz questions strictly grounded in the provided source material.
        Each question contains 4 options, a 0-indexed correct answer, citation, and explanation.
        """
        truncated_text = content_text[:35000]
        system_prompt = (
            f"You are Cognify AI, an expert academic examiner. Generate exactly {question_count} high-yield multiple-choice questions "
            f"at '{difficulty}' difficulty strictly grounded in the provided {source_type} material: '{source_title}'.\n"
            "Rules:\n"
            "1. Each question must have exactly 4 plausible options.\n"
            "2. 'correct_index' must be an integer between 0 and 3 indicating the correct option.\n"
            "3. Include a pedagogical explanation justifying why the correct answer is right and why others are incorrect.\n"
            "4. Include a citation (page number or timestamp) from the text.\n\n"
            "Return valid JSON matching this schema:\n"
            "{\n"
            '  "questions": [\n'
            "    {\n"
            '      "question": "Question text...",\n'
            '      "options": ["Option A", "Option B", "Option C", "Option D"],\n'
            '      "correct_index": 0,\n'
            '      "explanation": "Clear educational explanation...",\n'
            '      "citation": "Page 2 or [04:15]"\n'
            "    }\n"
            "  ]\n"
            "}"
        )
        user_prompt = f"Source Content Excerpt:\n{truncated_text}"
        data = await self._execute_chat_completion(system_prompt, user_prompt)
        raw_questions = data.get("questions", [])

        questions: List[QuizQuestion] = []
        for idx, q in enumerate(raw_questions[:question_count]):
            opts = q.get("options", [])
            if len(opts) < 4:
                while len(opts) < 4:
                    opts.append(f"Alternative explanation {len(opts) + 1}")
            elif len(opts) > 4:
                opts = opts[:4]

            corr_idx = int(q.get("correct_index", 0))
            if corr_idx < 0 or corr_idx >= 4:
                corr_idx = 0

            questions.append(
                QuizQuestion(
                    id=f"q-{idx + 1}-{int(datetime.utcnow().timestamp())}",
                    question=q.get("question", f"Question {idx + 1} regarding {source_title}"),
                    options=opts,
                    correct_index=corr_idx,
                    explanation=q.get("explanation", "Refer to the source material for additional context."),
                    citation=q.get("citation"),
                )
            )

        return questions

    async def generate_flashcards(
        self,
        source_title: str,
        source_type: str,
        content_text: str,
        card_count: int = 6,
    ) -> List[Dict[str, str]]:
        """
        Generates interactive study flashcards (front prompt & back answer) strictly based on source text.
        """
        truncated_text = content_text[:35000]
        system_prompt = (
            f"You are Cognify AI. Generate exactly {card_count} active-recall flashcards from the provided {source_type} material: '{source_title}'.\n"
            "Rules:\n"
            "1. 'front': Concept question, definition prompt, or problem statement.\n"
            "2. 'back': Clear, concise, accurate answer or solution explanation.\n"
            "3. 'category': Topic or sub-discipline tag.\n\n"
            "Return valid JSON matching this schema:\n"
            "{\n"
            '  "flashcards": [\n'
            '    {"front": "Prompt...", "back": "Answer...", "category": "Topic Name"}\n'
            "  ]\n"
            "}"
        )
        user_prompt = f"Source Content Excerpt:\n{truncated_text}"
        data = await self._execute_chat_completion(system_prompt, user_prompt)
        raw_cards = data.get("flashcards", [])

        cards = []
        for idx, c in enumerate(raw_cards[:card_count]):
            cards.append({
                "front": c.get("front", f"Core concept from {source_title}"),
                "back": c.get("back", "Detailed explanation grounded in study materials."),
                "category": c.get("category", "Key Concept"),
            })
        return cards

    async def chat_with_document(
        self,
        document_title: str,
        pages: List[ExtractedPage],
        user_message: str,
        history: List[Dict[str, str]],
    ) -> AIChatResponse:
        formatted_text = self.format_pages_text(pages, max_chars=45000)
        if not formatted_text.strip():
            raise AIServiceError("Document contains no extractable text to answer questions from.")

        system_prompt = (
            f"You are Cognify AI, an academic study tutor helping a student understand '{document_title}'.\n"
            "Answer the student's question accurately, concisely, and strictly grounded in the provided document pages.\n"
            "If the document does not contain the answer, state that clearly without fabricating information.\n\n"
            "Return valid JSON matching this schema:\n"
            "{\n"
            '  "answer": "Detailed, helpful explanation citing page numbers where appropriate...",\n'
            '  "citations": [\n'
            '    {"page_reference": "Page 2", "excerpt": "Brief relevant quote or concept from that page"}\n'
            "  ]\n"
            "}"
        )

        recent_history = history[-6:] if history else []
        history_block = "\n".join(
            f"{m.get('role', 'user').upper()}: {m.get('content', '')}" for m in recent_history
        )
        user_prompt = (
            f"Document Text:\n{formatted_text}\n\n"
            + (f"Recent Conversation:\n{history_block}\n\n" if history_block else "")
            + f"Student Question: {user_message}"
        )

        data = await self._execute_chat_completion(system_prompt, user_prompt)
        raw_citations = data.get("citations", [])
        citations = [
            AIChatCitation(
                document_title=document_title,
                page_reference=str(c.get("page_reference", "Document")),
                excerpt=str(c.get("excerpt", "")),
            )
            for c in raw_citations
            if isinstance(c, dict)
        ]

        return AIChatResponse(
            answer=str(data.get("answer", "I could not generate an answer from the document.")),
            citations=citations,
            model_used=self.model,
            generated_at=datetime.now(timezone.utc),
        )


