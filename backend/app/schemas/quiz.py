from datetime import datetime
from typing import List, Optional, Dict, Literal
from pydantic import BaseModel, Field


class QuizQuestion(BaseModel):
    id: str = Field(..., description="Unique question ID")
    question: str = Field(..., description="Question prompt text")
    options: List[str] = Field(..., description="List of exactly 4 multiple-choice options")
    correct_index: int = Field(..., ge=0, le=3, description="0-indexed pointer to correct option")
    explanation: str = Field(..., description="Pedagogical explanation of why this answer is correct")
    citation: Optional[str] = Field(default=None, description="Page number or timestamp citation from source material")


class QuizItem(BaseModel):
    id: str = Field(..., description="Unique quiz ID")
    title: str = Field(..., description="Descriptive title of quiz")
    source_title: str = Field(..., description="Title of document or lecture quiz was generated from")
    source_type: Literal["pdf", "youtube", "custom"] = Field(..., description="Source medium")
    source_id: str = Field(..., description="Associated document ID or YouTube video ID")
    question_count: int = Field(..., description="Total number of questions")
    difficulty: Literal["Easy", "Medium", "Hard"] = Field(default="Medium", description="Quiz difficulty level")
    questions: List[QuizQuestion] = Field(..., description="List of questions in quiz")
    best_score: Optional[int] = Field(default=None, description="Highest percentage score attained by student")
    last_attempt_date: Optional[str] = Field(default=None, description="Date of most recent attempt")
    created_at: datetime = Field(..., description="Timestamp of quiz generation")


class QuizGenerateRequest(BaseModel):
    source_type: Literal["pdf", "youtube"] = Field(..., description="Source medium")
    document_id: Optional[str] = Field(default=None, description="Document ID if source_type is pdf")
    video_url: Optional[str] = Field(default=None, description="YouTube URL or video ID if source_type is youtube")
    question_count: int = Field(default=5, ge=3, le=20, description="Desired number of questions")
    difficulty: Literal["Easy", "Medium", "Hard"] = Field(default="Medium", description="Desired difficulty")


class QuizAttemptSubmitRequest(BaseModel):
    selected_answers: Dict[int, int] = Field(
        ...,
        description="Map of question index to selected option index (e.g. {0: 1, 1: 3})"
    )


class QuestionReview(BaseModel):
    question_idx: int
    question: str
    options: List[str]
    selected_option: Optional[int]
    correct_option: int
    is_correct: bool
    explanation: str
    citation: Optional[str] = None


class QuizAttemptResult(BaseModel):
    attempt_id: str
    quiz_id: str
    quiz_title: str
    source_title: str
    total_questions: int
    correct_count: int
    score_percentage: int
    passed: bool
    completed_at: datetime
    review: List[QuestionReview]


class FlashcardItem(BaseModel):
    id: str = Field(..., description="Unique card ID")
    deck_id: str = Field(..., description="ID of parent deck")
    front: str = Field(..., description="Prompt or concept on front of card")
    back: str = Field(..., description="Answer or explanation on back of card")
    category: str = Field(default="Key Concept", description="Topic tag or category")
    source_title: str = Field(..., description="Source document or video name")
    source_type: Literal["pdf", "youtube", "custom"] = Field(..., description="Source medium")
    source_id: str = Field(..., description="ID of source PDF or video")
    repetition_count: int = Field(default=0, description="Number of times successfully recalled")
    ease_factor: float = Field(default=2.5, description="SM-2 ease factor")
    interval_days: int = Field(default=0, description="Current scheduled review interval in days")
    mastery_level: Literal["new", "learning", "mastered"] = Field(default="new", description="Current mastery state")
    last_reviewed_at: Optional[datetime] = Field(default=None, description="Last review timestamp")
    next_review_at: datetime = Field(..., description="Next scheduled review date")


class FlashcardDeck(BaseModel):
    id: str = Field(..., description="Unique deck ID")
    title: str = Field(..., description="Deck title")
    source_title: str = Field(..., description="Source title")
    source_type: Literal["pdf", "youtube", "custom"] = Field(..., description="Source medium")
    source_id: str = Field(..., description="ID of source material")
    card_count: int = Field(..., description="Total cards in deck")
    cards: List[FlashcardItem] = Field(..., description="Cards in deck")
    created_at: datetime = Field(..., description="Deck creation timestamp")


class FlashcardGenerateRequest(BaseModel):
    source_type: Literal["pdf", "youtube"] = Field(..., description="Source medium")
    document_id: Optional[str] = Field(default=None, description="Document ID if source is pdf")
    video_url: Optional[str] = Field(default=None, description="YouTube URL if source is youtube")
    card_count: int = Field(default=6, ge=3, le=25, description="Desired number of flashcards")


class FlashcardReviewRequest(BaseModel):
    card_id: str = Field(..., description="ID of card reviewed")
    rating: int = Field(..., ge=1, le=3, description="1=Again/Hard, 2=Good/Learning, 3=Easy/Mastered")


class SpacedRepetitionSummary(BaseModel):
    total_cards: int
    due_today_count: int
    new_count: int
    learning_count: int
    mastered_count: int
    total_quizzes: int
    total_attempts: int
    average_quiz_score: int
    recent_attempts: List[QuizAttemptResult]
