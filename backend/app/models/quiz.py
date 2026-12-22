import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from backend.app.db.base import Base


class QuizModel(Base):
    __tablename__ = "quizzes"

    id = Column(String(36), primary_key=True, default=lambda: f"quiz-{uuid.uuid4().hex[:10]}")
    user_id = Column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    title = Column(String(512), nullable=False)
    document_title = Column(String(512), nullable=True)
    source_type = Column(String(50), nullable=False, default="pdf")
    source_id = Column(String(255), nullable=False, default="custom")
    question_count = Column(Integer, nullable=False, default=4)
    difficulty = Column(String(50), nullable=False, default="Medium")
    questions = Column(JSON, nullable=False, default=list)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    user = relationship("User", back_populates="quizzes")


class QuizAttemptModel(Base):
    __tablename__ = "quiz_attempts"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    quiz_id = Column(String(36), nullable=False, index=True)
    user_id = Column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    score = Column(Integer, nullable=False)
    total_questions = Column(Integer, nullable=False)
    percentage = Column(Integer, nullable=False)
    question_reviews = Column(JSON, nullable=False, default=list)
    completed_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    user = relationship("User", back_populates="quiz_attempts")


class FlashcardDeckModel(Base):
    __tablename__ = "flashcard_decks"

    id = Column(String(36), primary_key=True, default=lambda: f"deck-{uuid.uuid4().hex[:10]}")
    user_id = Column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    title = Column(String(512), nullable=False)
    source_type = Column(String(50), nullable=False, default="pdf")
    source_id = Column(String(255), nullable=False, default="custom")
    card_count = Column(Integer, nullable=False, default=5)
    cards = Column(JSON, nullable=False, default=list)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    user = relationship("User", back_populates="flashcard_decks")

