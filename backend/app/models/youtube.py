import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from backend.app.db.base import Base


class YouTubeNoteModel(Base):
    __tablename__ = "youtube_notes"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    video_id = Column(String(64), nullable=False, index=True)
    video_url = Column(String(512), nullable=False)
    title = Column(String(512), nullable=False)
    duration_seconds = Column(Integer, nullable=False, default=0)
    transcript_data = Column(JSON, nullable=False, default=dict)
    ai_notes = Column(JSON, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    user = relationship("User", back_populates="youtube_notes")
