from datetime import datetime
from typing import List, Optional, Dict
from pydantic import BaseModel, Field


class DefinitionItem(BaseModel):
    term: str = Field(..., description="The key technical term or concept defined")
    definition: str = Field(..., description="Concise definition grounded in the document text")
    page_reference: Optional[int] = Field(default=None, description="Page number where the term appears")


class DocumentSummaryResponse(BaseModel):
    document_id: str = Field(..., description="ID of the parsed PDF document")
    document_title: str = Field(..., description="Title of the document")
    main_topic: str = Field(..., description="Central topic or thesis of the material")
    overview: str = Field(..., description="Executive synthesized overview of the document")
    important_concepts: List[str] = Field(..., description="Core conceptual pillars discussed")
    key_points: List[str] = Field(..., description="Crucial facts, findings, and takeaways with page citations")
    important_definitions: List[DefinitionItem] = Field(
        default_factory=list,
        description="Key vocabulary and formal definitions with page references",
    )
    concise_conclusion: str = Field(..., description="Concise summarizing conclusion")
    referenced_pages: List[int] = Field(..., description="List of document pages cited in this summary")
    model_used: str = Field(..., description="LLM model used for generation")
    generated_at: datetime = Field(..., description="Timestamp of generation")


class StudyNoteSection(BaseModel):
    heading: str = Field(..., description="Section title or theme")
    bullet_points: List[str] = Field(..., description="Detailed explanatory bullet points")
    page_references: List[int] = Field(default_factory=list, description="Pages from which this section is derived")
    key_takeaway: Optional[str] = Field(default=None, description="High-yield exam takeaway for this section")


class StudyNotesResponse(BaseModel):
    document_id: str = Field(..., description="ID of the parsed PDF document")
    document_title: str = Field(..., description="Title of the document")
    sections: List[StudyNoteSection] = Field(..., description="Structured modular sections of study notes")
    formatted_notes_markdown: str = Field(
        ...,
        description="Complete formatted Markdown representation ready for student review or copying",
    )
    referenced_pages: List[int] = Field(..., description="Pages cited in notes")
    model_used: str = Field(..., description="LLM model used for generation")
    generated_at: datetime = Field(..., description="Timestamp of generation")


class AIProviderInfo(BaseModel):
    id: str = Field(..., description="Provider identifier ('gemini' or 'openai')")
    label: str = Field(..., description="Human-readable provider name")
    model: str = Field(..., description="Configured model name for this provider")
    is_configured: bool = Field(..., description="Whether an API key is set in backend/.env")


class AIStatusResponse(BaseModel):
    provider: str = Field(..., description="Active configured AI provider (openai, gemini)")
    model: str = Field(..., description="Configured model name")
    is_configured: bool = Field(..., description="Whether an active API key is configured in backend environment")
    message: str = Field(..., description="Status summary or setup instructions")
    providers: List[AIProviderInfo] = Field(default_factory=list, description="All supported providers and readiness")


class AIProviderUpdateRequest(BaseModel):
    provider: str = Field(..., description="Target AI provider ('gemini' or 'openai')")


class AIChatHistoryMessage(BaseModel):
    role: str = Field(..., description="'user' or 'assistant'")
    content: str = Field(..., description="Message content")


class AIChatRequest(BaseModel):
    document_id: str = Field(..., description="Target document ID for grounded context")
    message: str = Field(..., min_length=1, max_length=4000, description="User question")
    history: List[AIChatHistoryMessage] = Field(default_factory=list, description="Previous turns")


class AIChatCitation(BaseModel):
    document_title: str
    page_reference: str
    excerpt: str


class AIChatResponse(BaseModel):
    answer: str
    citations: List[AIChatCitation] = Field(default_factory=list)
    model_used: str
    generated_at: datetime
