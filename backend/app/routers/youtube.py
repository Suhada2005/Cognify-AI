import logging
from typing import Optional, List
from fastapi import APIRouter, HTTPException, status, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.session import get_db
from backend.app.core.security import get_optional_user
from backend.app.models.user import User
from backend.app.models.youtube import YouTubeNoteModel

from backend.app.schemas.youtube import (
    YouTubeProcessRequest,
    YouTubeTranscriptResponse,
    YouTubeAINotesResponse,
    YouTubeFullProcessResponse,
)
from backend.app.services.youtube_service import (
    youtube_service,
    YouTubeInvalidUrlError,
    YouTubeTranscriptsDisabledError,
    YouTubeNoTranscriptFoundError,
    YouTubeVideoUnavailableError,
    YouTubeRateLimitError,
    YouTubeNetworkError,
    YouTubeServiceException,
)
from backend.app.services.ai.factory import get_llm_service
from backend.app.services.ai.exceptions import (
    AIConfigurationError,
    AIRateLimitError,
    AITimeoutError,
    AIServiceError,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/youtube", tags=["YouTube Learning"])


@router.post(
    "/transcript",
    response_model=YouTubeTranscriptResponse,
    summary="Retrieve captions and transcript for a YouTube video",
    description="Validates the YouTube URL and retrieves available captions without downloading video files.",
)
async def get_transcript(request: YouTubeProcessRequest):
    try:
        return youtube_service.fetch_video_transcript(request.url)
    except YouTubeInvalidUrlError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except YouTubeTranscriptsDisabledError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except YouTubeNoTranscriptFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    except YouTubeVideoUnavailableError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    except YouTubeRateLimitError as e:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(e),
        )
    except YouTubeNetworkError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e),
        )
    except YouTubeServiceException as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )
    except Exception as e:
        logger.exception("Unexpected error fetching YouTube transcript: %s", str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An unexpected error occurred while fetching the transcript: {str(e)}",
        )


@router.post(
    "/process",
    response_model=YouTubeFullProcessResponse,
    summary="Process YouTube video: retrieve transcript and generate AI study notes",
    description="Retrieves the real transcript and synthesizes structured study notes using the configured AI service.",
)
async def process_youtube_video(
    request: YouTubeProcessRequest,
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    # Step 1: Retrieve actual transcript
    try:
        transcript = youtube_service.fetch_video_transcript(request.url)
    except YouTubeInvalidUrlError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except YouTubeTranscriptsDisabledError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except YouTubeNoTranscriptFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except YouTubeVideoUnavailableError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except YouTubeRateLimitError as e:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(e))
    except YouTubeNetworkError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))
    except Exception as e:
        logger.exception("Transcript retrieval error: %s", str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve transcript: {str(e)}",
        )

    # Step 2: Generate AI notes if requested
    if not request.generate_ai_notes:
        return YouTubeFullProcessResponse(
            transcript=transcript,
            ai_notes=None,
            ai_status_message="Transcript retrieved successfully. AI note generation was not requested.",
        )

    # Step 3: Run AI synthesis using provider abstraction
    try:
        llm = get_llm_service()
        notes = await llm.generate_youtube_notes(
            video_id=transcript.video_id,
            video_url=transcript.video_url,
            snippets=transcript.snippets,
        )
        try:
            db_note = YouTubeNoteModel(
                user_id=current_user.id if current_user else None,
                video_id=transcript.video_id,
                video_url=transcript.video_url,
                title=notes.title if hasattr(notes, "title") and notes.title else f"YouTube Video ({transcript.video_id})",
                duration_seconds=transcript.total_duration_seconds,
                transcript_data=transcript.model_dump(mode="json"),
                ai_notes=notes.model_dump(mode="json"),
            )
            db.add(db_note)
            await db.flush()
        except Exception as dbe:
            logger.warning("Could not persist YouTube note to DB: %s", dbe)

        return YouTubeFullProcessResponse(
            transcript=transcript,
            ai_notes=notes,
            ai_status_message=None,
        )
    except AIConfigurationError as e:
        return YouTubeFullProcessResponse(
            transcript=transcript,
            ai_notes=None,
            ai_status_message=(
                f"Transcript retrieved successfully! Note: AI generation is currently disabled because "
                f"no API key is configured ({e.message}). Set OPENAI_API_KEY or GEMINI_API_KEY in backend/.env."
            ),
        )
    except (AIRateLimitError, AITimeoutError, AIServiceError) as e:
        logger.warning("AI generation warning during YouTube processing: %s", str(e))
        return YouTubeFullProcessResponse(
            transcript=transcript,
            ai_notes=None,
            ai_status_message=f"Transcript retrieved successfully, but AI note generation encountered an issue: {str(e)}",
        )
    except Exception as e:
        logger.exception("Unexpected AI error during YouTube processing: %s", str(e))
        return YouTubeFullProcessResponse(
            transcript=transcript,
            ai_notes=None,
            ai_status_message=f"Transcript retrieved successfully, but AI processing failed: {str(e)}",
        )


@router.get(
    "/notes",
    summary="List saved YouTube study notes",
    description="Returns saved YouTube notes belonging to the authenticated user, or guest notes if unauthenticated.",
)
async def list_youtube_notes(
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        if current_user:
            stmt = select(YouTubeNoteModel).where(YouTubeNoteModel.user_id == current_user.id).order_by(YouTubeNoteModel.created_at.desc())
        else:
            stmt = select(YouTubeNoteModel).where(YouTubeNoteModel.user_id == None).order_by(YouTubeNoteModel.created_at.desc())
        res = await db.execute(stmt)
        notes = res.scalars().all()
        return [
            {
                "id": n.id,
                "video_id": n.video_id,
                "video_url": n.video_url,
                "title": n.title,
                "duration_seconds": n.duration_seconds,
                "transcript": n.transcript_data,
                "ai_notes": n.ai_notes,
                "created_at": n.created_at.isoformat() if n.created_at else None,
            }
            for n in notes
        ]
    except Exception as e:
        logger.warning("Error fetching YouTube notes: %s", e)
        return []


@router.delete(
    "/notes/{note_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete a saved YouTube note",
)
async def delete_youtube_note(
    note_id: str,
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(YouTubeNoteModel).where(YouTubeNoteModel.id == note_id)
    res = await db.execute(stmt)
    note_record = res.scalar_one_or_none()
    if not note_record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="YouTube note not found.")
    if note_record.user_id is not None and (not current_user or current_user.id != note_record.user_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to delete this private YouTube note.",
        )
    await db.delete(note_record)
    await db.flush()
    return {"message": f"YouTube note '{note_id}' deleted successfully."}
