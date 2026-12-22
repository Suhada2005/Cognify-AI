import logging
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, HTTPException, status, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.session import get_db
from backend.app.models.user import User
from backend.app.models.quiz import QuizModel, QuizAttemptModel, FlashcardDeckModel
from backend.app.core.security import get_optional_user
from backend.app.routers.documents import _verify_document_ownership
from backend.app.schemas.quiz import (
    QuizItem,
    QuizQuestion,
    QuizGenerateRequest,
    QuizAttemptSubmitRequest,
    QuizAttemptResult,
    QuestionReview,
    FlashcardDeck,
    FlashcardItem,
    FlashcardGenerateRequest,
    FlashcardReviewRequest,
    SpacedRepetitionSummary,
)
from backend.app.services.quiz_service import quiz_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["Quizzes & Spaced Repetition"])


# -----------------------------------------------------------------------------
# Ownership Verification Helpers
# -----------------------------------------------------------------------------
async def _verify_quiz_ownership(
    quiz_id: str,
    current_user: Optional[User],
    db: AsyncSession,
) -> Optional[QuizModel]:
    try:
        stmt = select(QuizModel).where(QuizModel.id == quiz_id)
        res = await db.execute(stmt)
        db_quiz = res.scalar_one_or_none()
        if db_quiz and db_quiz.user_id is not None:
            if not current_user or current_user.id != db_quiz.user_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You do not have permission to access this private quiz.",
                )
        return db_quiz
    except HTTPException:
        raise
    except Exception:
        return None


async def _verify_deck_ownership(
    deck_id: str,
    current_user: Optional[User],
    db: AsyncSession,
) -> Optional[FlashcardDeckModel]:
    try:
        stmt = select(FlashcardDeckModel).where(FlashcardDeckModel.id == deck_id)
        res = await db.execute(stmt)
        db_deck = res.scalar_one_or_none()
        if db_deck and db_deck.user_id is not None:
            if not current_user or current_user.id != db_deck.user_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You do not have permission to access this private flashcard deck.",
                )
        return db_deck
    except HTTPException:
        raise
    except Exception:
        return None


# -----------------------------------------------------------------------------
# Quiz Endpoints (with Database & User Ownership Support)
# -----------------------------------------------------------------------------
@router.get(
    "/quizzes",
    response_model=List[QuizItem],
    summary="List all available practice quizzes",
)
async def list_quizzes(
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user:
        stmt = select(QuizModel).where(QuizModel.user_id == current_user.id).order_by(QuizModel.created_at.desc())
        res = await db.execute(stmt)
        db_quizzes = res.scalars().all()
        return [
            QuizItem(
                id=q.id,
                title=q.title,
                source_title=q.document_title or "Source Material",
                source_type=q.source_type,
                source_id=q.source_id,
                question_count=q.question_count,
                difficulty=q.difficulty,
                created_at=q.created_at,
                questions=[QuizQuestion(**item) for item in q.questions],
            )
            for q in db_quizzes
        ]
    return quiz_service.list_quizzes()


@router.get(
    "/quizzes/{quiz_id}",
    response_model=QuizItem,
    summary="Get single quiz by ID",
)
async def get_quiz(
    quiz_id: str,
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    db_quiz = await _verify_quiz_ownership(quiz_id, current_user, db)
    if db_quiz:
        return QuizItem(
            id=db_quiz.id,
            title=db_quiz.title,
            source_title=db_quiz.document_title or "Source Material",
            source_type=db_quiz.source_type,
            source_id=db_quiz.source_id,
            question_count=db_quiz.question_count,
            difficulty=db_quiz.difficulty,
            created_at=db_quiz.created_at,
            questions=[QuizQuestion(**item) for item in db_quiz.questions],
        )

    quiz = quiz_service.get_quiz_by_id(quiz_id)
    if not quiz:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Quiz '{quiz_id}' not found.",
        )
    return quiz


@router.post(
    "/quizzes/generate",
    response_model=QuizItem,
    status_code=status.HTTP_201_CREATED,
    summary="Generate AI practice quiz from PDF or YouTube lecture",
)
async def generate_quiz(
    request: QuizGenerateRequest,
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    if request.source_type == "pdf" and request.document_id:
        await _verify_document_ownership(request.document_id, current_user, db)
    try:
        quiz = await quiz_service.generate_quiz_from_source(
            source_type=request.source_type,
            document_id=request.document_id,
            video_url=request.video_url,
            question_count=request.question_count,
            difficulty=request.difficulty,
        )
        try:
            db_quiz = QuizModel(
                id=quiz.id,
                user_id=current_user.id if current_user else None,
                title=quiz.title,
                document_title=quiz.source_title,
                source_type=quiz.source_type,
                source_id=quiz.source_id or "custom",
                question_count=quiz.question_count,
                difficulty=quiz.difficulty,
                questions=[q.model_dump(mode="json") for q in quiz.questions],
            )
            db.add(db_quiz)
            await db.flush()
        except Exception as dbe:
            logger.warning("Could not persist quiz to DB: %s", dbe)

        return quiz
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.exception("Unexpected error generating quiz: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate quiz: {str(e)}",
        )


@router.delete(
    "/quizzes/{quiz_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete a practice quiz",
)
async def delete_quiz(
    quiz_id: str,
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    db_quiz = await _verify_quiz_ownership(quiz_id, current_user, db)
    if db_quiz:
        if not current_user or current_user.id != db_quiz.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to delete this private quiz.",
            )
        await db.delete(db_quiz)
        await db.flush()
        return {"message": f"Quiz '{quiz_id}' deleted successfully."}

    return {"message": f"Quiz '{quiz_id}' deleted successfully."}


@router.post(
    "/quizzes/{quiz_id}/submit",
    response_model=QuizAttemptResult,
    summary="Submit quiz attempt and receive instant score & explanation review",
)
async def submit_quiz_attempt(
    quiz_id: str,
    request: QuizAttemptSubmitRequest,
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    await _verify_quiz_ownership(quiz_id, current_user, db)
    try:
        result = quiz_service.evaluate_quiz_attempt(
            quiz_id=quiz_id,
            selected_answers=request.selected_answers,
        )
        try:
            db_attempt = QuizAttemptModel(
                id=result.attempt_id,
                quiz_id=quiz_id,
                user_id=current_user.id if current_user else None,
                score=result.correct_count,
                total_questions=result.total_questions,
                percentage=result.score_percentage,
                question_reviews=[r.model_dump(mode="json") for r in result.review],
                completed_at=result.completed_at,
            )
            db.add(db_attempt)
            await db.flush()
        except Exception as dbe:
            logger.warning("Could not persist attempt to DB: %s", dbe)
        return result
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        logger.exception("Error evaluating quiz attempt: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to submit quiz attempt: {str(e)}",
        )


@router.get(
    "/quizzes/attempts/history",
    response_model=List[QuizAttemptResult],
    summary="Get past quiz attempt history",
)
async def get_quiz_attempts(
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user:
        stmt = select(QuizAttemptModel).where(QuizAttemptModel.user_id == current_user.id).order_by(QuizAttemptModel.completed_at.desc())
        res = await db.execute(stmt)
        db_attempts = res.scalars().all()
        return [
            QuizAttemptResult(
                attempt_id=a.id,
                quiz_id=a.quiz_id,
                quiz_title="Practice Exam",
                source_title="Source Material",
                total_questions=a.total_questions,
                correct_count=a.score,
                score_percentage=a.percentage,
                passed=a.percentage >= 60,
                completed_at=a.completed_at,
                review=[QuestionReview(**r) for r in a.question_reviews],
            )
            for a in db_attempts
        ]
    return quiz_service.get_attempt_history()


# -----------------------------------------------------------------------------
# Flashcard & Spaced Repetition Endpoints (with Database & User Ownership Support)
# -----------------------------------------------------------------------------
@router.get(
    "/flashcards/decks",
    response_model=List[FlashcardDeck],
    summary="List all flashcard decks",
)
async def list_flashcard_decks(
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user:
        stmt = select(FlashcardDeckModel).where(FlashcardDeckModel.user_id == current_user.id).order_by(FlashcardDeckModel.created_at.desc())
        res = await db.execute(stmt)
        db_decks = res.scalars().all()
        return [
            FlashcardDeck(
                id=d.id,
                title=d.title,
                source_title=d.title or "Source Material",
                source_type=d.source_type,
                source_id=d.source_id,
                card_count=d.card_count,
                created_at=d.created_at,
                cards=[FlashcardItem(**c) for c in d.cards],
            )
            for d in db_decks
        ]
    return quiz_service.list_flashcard_decks()


@router.get(
    "/flashcards/decks/{deck_id}",
    response_model=FlashcardDeck,
    summary="Get flashcard deck by ID",
)
async def get_flashcard_deck(
    deck_id: str,
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    db_deck = await _verify_deck_ownership(deck_id, current_user, db)
    if db_deck:
        return FlashcardDeck(
            id=db_deck.id,
            title=db_deck.title,
            source_title=db_deck.title or "Source Material",
            source_type=db_deck.source_type,
            source_id=db_deck.source_id,
            card_count=db_deck.card_count,
            created_at=db_deck.created_at,
            cards=[FlashcardItem(**c) for c in db_deck.cards],
        )

    deck = quiz_service.get_flashcard_deck_by_id(deck_id)
    if not deck:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Flashcard deck '{deck_id}' not found.",
        )
    return deck


@router.post(
    "/flashcards/generate",
    response_model=FlashcardDeck,
    status_code=status.HTTP_201_CREATED,
    summary="Generate active-recall flashcard deck from PDF or YouTube material",
)
async def generate_flashcard_deck(
    request: FlashcardGenerateRequest,
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    if request.source_type == "pdf" and request.document_id:
        await _verify_document_ownership(request.document_id, current_user, db)
    try:
        deck = await quiz_service.generate_flashcard_deck_from_source(
            source_type=request.source_type,
            document_id=request.document_id,
            video_url=request.video_url,
            card_count=request.card_count,
        )
        try:
            db_deck = FlashcardDeckModel(
                id=deck.id,
                user_id=current_user.id if current_user else None,
                title=deck.title,
                source_type=deck.source_type,
                source_id=deck.source_id or "custom",
                card_count=deck.card_count,
                cards=[c.model_dump(mode="json") for c in deck.cards],
            )
            db.add(db_deck)
            await db.flush()
        except Exception as dbe:
            logger.warning("Could not persist flashcard deck to DB: %s", dbe)
        return deck
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.exception("Unexpected error generating flashcards: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate flashcard deck: {str(e)}",
        )


@router.delete(
    "/flashcards/decks/{deck_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete a flashcard deck",
)
async def delete_flashcard_deck(
    deck_id: str,
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    db_deck = await _verify_deck_ownership(deck_id, current_user, db)
    if db_deck:
        if not current_user or current_user.id != db_deck.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to delete this private flashcard deck.",
            )
        await db.delete(db_deck)
        await db.flush()
        return {"message": f"Flashcard deck '{deck_id}' deleted successfully."}

    return {"message": f"Flashcard deck '{deck_id}' deleted successfully."}


@router.post(
    "/flashcards/review",
    response_model=FlashcardItem,
    summary="Record student flashcard review and schedule next review date via SM-2",
)
async def review_flashcard(
    request: FlashcardReviewRequest,
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        card, deck_obj = quiz_service.review_flashcard_spaced_repetition(
            card_id=request.card_id,
            rating=request.rating,
        )
        # If deck is in DB, verify ownership and update card state in DB
        deck_id = getattr(deck_obj, "id", None) or (deck_obj if isinstance(deck_obj, str) else None)
        if deck_id:
            db_deck = await _verify_deck_ownership(deck_id, current_user, db)
            if db_deck:
                updated_cards = []
                for c in db_deck.cards:
                    if c.get("id") == card.id:
                        updated_cards.append(card.model_dump(mode="json"))
                    else:
                        updated_cards.append(c)
                db_deck.cards = updated_cards
                await db.flush()
        return card
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        logger.exception("Error updating flashcard review: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to record flashcard review: {str(e)}",
        )


@router.get(
    "/flashcards/due",
    response_model=List[FlashcardItem],
    summary="Get flashcards currently due for spaced repetition revision",
)
async def get_due_flashcards(
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user:
        return quiz_service.get_cards_due_for_review()

    stmt = select(FlashcardDeckModel).where(FlashcardDeckModel.user_id == current_user.id)
    res = await db.execute(stmt)
    db_decks = res.scalars().all()

    now = datetime.now(timezone.utc)
    due: List[FlashcardItem] = []
    for d in db_decks:
        for raw_card in d.cards or []:
            card = FlashcardItem(**raw_card)
            if card.next_review_at is None:
                due.append(card)
            else:
                review_dt = card.next_review_at
                if review_dt.tzinfo is None:
                    review_dt = review_dt.replace(tzinfo=timezone.utc)
                if review_dt <= now:
                    due.append(card)
    return due


@router.get(
    "/quizzes/summary/metrics",
    response_model=SpacedRepetitionSummary,
    summary="Get overall spaced repetition dashboard metrics and retention stats",
)
async def get_summary_metrics(
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user:
        return quiz_service.get_summary_metrics()

    decks_res = await db.execute(
        select(FlashcardDeckModel).where(FlashcardDeckModel.user_id == current_user.id)
    )
    db_decks = decks_res.scalars().all()

    quizzes_res = await db.execute(
        select(QuizModel).where(QuizModel.user_id == current_user.id)
    )
    db_quizzes = quizzes_res.scalars().all()

    attempts_res = await db.execute(
        select(QuizAttemptModel)
        .where(QuizAttemptModel.user_id == current_user.id)
        .order_by(QuizAttemptModel.completed_at.desc())
    )
    db_attempts = attempts_res.scalars().all()

    now = datetime.now(timezone.utc)
    total_cards = 0
    due_count = 0
    new_count = 0
    learning_count = 0
    mastered_count = 0

    for d in db_decks:
        for raw_card in d.cards or []:
            card = FlashcardItem(**raw_card)
            total_cards += 1
            if card.repetition_count == 0:
                new_count += 1
            elif card.interval_days >= 6:
                mastered_count += 1
            else:
                learning_count += 1

            if card.next_review_at is None:
                due_count += 1
            else:
                review_dt = card.next_review_at
                if review_dt.tzinfo is None:
                    review_dt = review_dt.replace(tzinfo=timezone.utc)
                if review_dt <= now:
                    due_count += 1

    total_attempts = len(db_attempts)
    avg_score = (
        round(sum(a.percentage for a in db_attempts) / total_attempts, 1)
        if total_attempts > 0
        else 0.0
    )

    quiz_titles = {q.id: (q.title, q.document_title or "Source Material") for q in db_quizzes}
    recent_attempts = [
        QuizAttemptResult(
            attempt_id=a.id,
            quiz_id=a.quiz_id,
            quiz_title=quiz_titles.get(a.quiz_id, ("Practice Exam", "Source Material"))[0],
            source_title=quiz_titles.get(a.quiz_id, ("Practice Exam", "Source Material"))[1],
            total_questions=a.total_questions,
            correct_count=a.score,
            score_percentage=a.percentage,
            passed=a.percentage >= 60,
            completed_at=a.completed_at,
            review=[QuestionReview(**r) for r in a.question_reviews],
        )
        for a in db_attempts[:5]
    ]

    return SpacedRepetitionSummary(
        total_cards=total_cards,
        due_today_count=due_count,
        new_count=new_count,
        learning_count=learning_count,
        mastered_count=mastered_count,
        total_quizzes=len(db_quizzes),
        total_attempts=total_attempts,
        average_quiz_score=avg_score,
        recent_attempts=recent_attempts,
    )
