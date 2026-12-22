import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Boolean, DateTime
from sqlalchemy.orm import relationship
from backend.app.db.base import Base


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=True)  # Nullable for Google OAuth users
    full_name = Column(String(255), nullable=False)
    avatar_url = Column(String(1024), nullable=True)
    institution = Column(String(255), nullable=True)
    major = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    oauth_accounts = relationship(
        "OAuthAccount",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    refresh_tokens = relationship(
        "RefreshToken",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    documents = relationship(
        "Document",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    quizzes = relationship(
        "QuizModel",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    quiz_attempts = relationship(
        "QuizAttemptModel",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    flashcard_decks = relationship(
        "FlashcardDeckModel",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    youtube_notes = relationship(
        "YouTubeNoteModel",
        back_populates="user",
        cascade="all, delete-orphan",
    )

