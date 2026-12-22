import os
import sys

# Ensure standard UTF-8 console output on Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

sys.path.insert(0, os.path.abspath("."))
import unittest
from unittest.mock import MagicMock, patch
from datetime import datetime, timezone, timedelta

from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.schemas.quiz import (
    QuizQuestion,
    QuizItem,
    QuizAttemptResult,
    FlashcardDeck,
    FlashcardItem,
    SpacedRepetitionSummary,
)
from backend.app.services.quiz_service import quiz_service


class TestPhase5QuizzesAndFlashcards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        print("\n=======================================================")
        print("STARTING STAGE 3: PHASE 5 QUIZZES & SPACED REPETITION TESTS")
        print("=======================================================\n")

    # -------------------------------------------------------------------------
    # 1. Schemas & Model Integrity
    # -------------------------------------------------------------------------
    def test_01_question_schema_validation(self):
        print("\n[TEST 5.1] Quiz Question 4-Option Schema Validation")
        q = QuizQuestion(
            id="test-q1",
            question="What is the time complexity of lookup in a hash map?",
            options=["O(1) average case", "O(n^2)", "O(log n)", "O(n!)"],
            correct_index=0,
            explanation="Hash maps provide expected O(1) time complexity assuming a good hash function.",
            citation="[Page 4]",
        )
        self.assertEqual(len(q.options), 4)
        self.assertEqual(q.correct_index, 0)
        self.assertEqual(q.citation, "[Page 4]")
        print("  [PASS] 4-option question schema verified with citation & explanation")

    # -------------------------------------------------------------------------
    # 2. Spaced Repetition (SM-2 Algorithm) Scheduling
    # -------------------------------------------------------------------------
    def test_02_spaced_repetition_rating_hard(self):
        print("\n[TEST 5.2] Spaced Repetition Rating 1 ('Again / Hard')")
        # Create a test deck with 1 card
        now = datetime.now(timezone.utc)
        test_deck = FlashcardDeck(
            id="deck-sr-test-hard",
            title="SR Hard Test Deck",
            source_title="Test Source",
            source_type="custom",
            source_id="test",
            card_count=1,
            created_at=now,
            cards=[
                FlashcardItem(
                    id="card-sr-hard",
                    deck_id="deck-sr-test-hard",
                    front="Hard Question",
                    back="Hard Answer",
                    category="Memory",
                    source_title="Test",
                    source_type="custom",
                    source_id="test",
                    repetition_count=3,
                    ease_factor=2.5,
                    interval_days=6,
                    mastery_level="mastered",
                    last_reviewed_at=None,
                    next_review_at=now,
                )
            ],
        )
        quiz_service.save_flashcard_deck(test_deck)

        card, _ = quiz_service.review_flashcard_spaced_repetition("card-sr-hard", rating=1)
        self.assertEqual(card.repetition_count, 0)
        self.assertEqual(card.interval_days, 1)
        self.assertEqual(card.mastery_level, "learning")
        self.assertLess(card.ease_factor, 2.5)
        print("  [PASS] Rating 1 correctly resets interval to 1 day and downgrades to 'learning'")

    def test_03_spaced_repetition_rating_good_and_easy(self):
        print("\n[TEST 5.3] Spaced Repetition Rating 2 ('Good') & Rating 3 ('Easy')")
        now = datetime.now(timezone.utc)
        test_deck = FlashcardDeck(
            id="deck-sr-test-prog",
            title="SR Progression Deck",
            source_title="Test Source",
            source_type="custom",
            source_id="test",
            card_count=2,
            created_at=now,
            cards=[
                FlashcardItem(
                    id="card-good-prog",
                    deck_id="deck-sr-test-prog",
                    front="Good Q",
                    back="Good A",
                    category="Progression",
                    source_title="Test",
                    source_type="custom",
                    source_id="test",
                    repetition_count=1,
                    ease_factor=2.5,
                    interval_days=1,
                    mastery_level="learning",
                    last_reviewed_at=None,
                    next_review_at=now,
                ),
                FlashcardItem(
                    id="card-easy-prog",
                    deck_id="deck-sr-test-prog",
                    front="Easy Q",
                    back="Easy A",
                    category="Progression",
                    source_title="Test",
                    source_type="custom",
                    source_id="test",
                    repetition_count=0,
                    ease_factor=2.5,
                    interval_days=0,
                    mastery_level="new",
                    last_reviewed_at=None,
                    next_review_at=now,
                ),
            ],
        )
        quiz_service.save_flashcard_deck(test_deck)

        # Review card 1 with rating 2 (Good) -> interval should become 3 days
        c1, _ = quiz_service.review_flashcard_spaced_repetition("card-good-prog", rating=2)
        self.assertEqual(c1.repetition_count, 2)
        self.assertEqual(c1.interval_days, 3)

        # Review card 2 with rating 3 (Easy) -> interval should jump to 3+ days and mark mastered
        c2, _ = quiz_service.review_flashcard_spaced_repetition("card-easy-prog", rating=3)
        self.assertEqual(c2.repetition_count, 1)
        self.assertGreaterEqual(c2.interval_days, 3)
        self.assertEqual(c2.mastery_level, "mastered")
        self.assertGreater(c2.ease_factor, 2.5)
        print("  [PASS] SM-2 intervals and ease factor progression verified for Good and Easy ratings")

    # -------------------------------------------------------------------------
    # 3. Quiz Evaluation, Scoring & Explanation Details
    # -------------------------------------------------------------------------
    def test_04_quiz_evaluation_and_scoring(self):
        print("\n[TEST 5.4] Quiz Answer Evaluation & Scoring Logic")
        quizzes = quiz_service.list_quizzes()
        self.assertGreater(len(quizzes), 0)
        target_quiz = quizzes[0]

        # Submit answers: answer question 0 correctly, question 1 incorrectly
        selected = {0: target_quiz.questions[0].correct_index, 1: (target_quiz.questions[1].correct_index + 1) % 4}
        result = quiz_service.evaluate_quiz_attempt(target_quiz.id, selected)

        self.assertEqual(result.quiz_id, target_quiz.id)
        self.assertEqual(result.total_questions, len(target_quiz.questions))
        self.assertEqual(result.review[0].is_correct, True)
        self.assertEqual(result.review[1].is_correct, False)
        self.assertIsNotNone(result.review[0].explanation)
        self.assertIsNotNone(result.score_percentage)
        print(f"  [PASS] Quiz scored: {result.correct_count}/{result.total_questions} ({result.score_percentage}%)")
        print(f"  [PASS] Detailed question breakdown and explanations verified")

    # -------------------------------------------------------------------------
    # 4. Endpoints & REST API Integration
    # -------------------------------------------------------------------------
    def test_05_quizzes_rest_api_endpoints(self):
        print("\n[TEST 5.5] Quizzes & Attempts REST API Endpoints")
        # 1. GET /api/quizzes
        res = self.client.get("/api/quizzes")
        self.assertEqual(res.status_code, 200)
        quizzes_list = res.json()
        self.assertIsInstance(quizzes_list, list)
        self.assertGreater(len(quizzes_list), 0)
        quiz_id = quizzes_list[0]["id"]
        print(f"  [PASS] GET /api/quizzes returned {len(quizzes_list)} practice tests")

        # 2. GET /api/quizzes/{id}
        res_single = self.client.get(f"/api/quizzes/{quiz_id}")
        self.assertEqual(res_single.status_code, 200)
        data = res_single.json()
        self.assertEqual(data["id"], quiz_id)
        self.assertGreater(len(data["questions"]), 0)
        print(f"  [PASS] GET /api/quizzes/{quiz_id} returned active quiz with {len(data['questions'])} questions")

        # 3. POST /api/quizzes/{id}/submit
        submit_res = self.client.post(
            f"/api/quizzes/{quiz_id}/submit",
            json={"selected_answers": {0: data["questions"][0]["correct_index"]}},
        )
        self.assertEqual(submit_res.status_code, 200)
        eval_data = submit_res.json()
        self.assertIn("score_percentage", eval_data)
        self.assertIn("review", eval_data)
        print(f"  [PASS] POST /api/quizzes/{quiz_id}/submit evaluated exam successfully")

        # 4. GET /api/quizzes/attempts/history
        att_res = self.client.get("/api/quizzes/attempts/history")
        self.assertEqual(att_res.status_code, 200)
        attempts = att_res.json()
        self.assertGreater(len(attempts), 0)
        print(f"  [PASS] GET /api/quizzes/attempts/history returned {len(attempts)} historical attempts")

    def test_06_flashcards_rest_api_endpoints(self):
        print("\n[TEST 5.6] Flashcards & Spaced Repetition REST API Endpoints")
        # 1. GET /api/flashcards/decks
        res = self.client.get("/api/flashcards/decks")
        self.assertEqual(res.status_code, 200)
        decks = res.json()
        self.assertGreater(len(decks), 0)
        target_deck = decks[0]
        card_id = target_deck["cards"][0]["id"]
        print(f"  [PASS] GET /api/flashcards/decks returned {len(decks)} decks")

        # 2. POST /api/flashcards/review
        review_res = self.client.post(
            "/api/flashcards/review",
            json={"card_id": card_id, "rating": 3},
        )
        self.assertEqual(review_res.status_code, 200)
        updated_card = review_res.json()
        self.assertEqual(updated_card["id"], card_id)
        self.assertEqual(updated_card["mastery_level"], "mastered")
        print(f"  [PASS] POST /api/flashcards/review scheduled next review date via SM-2")

        # 3. GET /api/flashcards/due
        due_res = self.client.get("/api/flashcards/due")
        self.assertEqual(due_res.status_code, 200)
        due_cards = due_res.json()
        self.assertIsInstance(due_cards, list)
        print(f"  [PASS] GET /api/flashcards/due returned {len(due_cards)} cards due for revision")

        # 4. GET /api/quizzes/summary/metrics
        summary_res = self.client.get("/api/quizzes/summary/metrics")
        self.assertEqual(summary_res.status_code, 200)
        metrics = summary_res.json()
        self.assertIn("total_cards", metrics)
        self.assertIn("due_today_count", metrics)
        self.assertIn("mastered_count", metrics)
        self.assertIn("average_quiz_score", metrics)
        print(f"  [PASS] GET /api/quizzes/summary/metrics returned active retention analytics")

    # -------------------------------------------------------------------------
    # 5. Quiz & Flashcard Generation from Source Material
    # -------------------------------------------------------------------------
    def test_07_quiz_and_flashcard_generation(self):
        print("\n[TEST 5.7] Quiz & Flashcard Generation from Source Material")
        # Test fallback generator with realistic academic content
        content = (
            "Dynamic programming combines subproblem solutions. "
            "Memoization stores computed function values in a hash table. "
            "The Fibonacci numbers satisfy the recurrence relation F(n) = F(n-1) + F(n-2). "
            "Directed acyclic graphs represent subproblem dependencies. "
            "Homeostatic synaptic scaling stabilizes neural firing rates."
        )
        questions = quiz_service._generate_fallback_questions("Algorithms Foundations", content, question_count=3, difficulty="Medium")
        self.assertEqual(len(questions), 3)
        for q in questions:
            self.assertEqual(len(q.options), 4)
            self.assertEqual(q.correct_index, 0)
            self.assertIsNotNone(q.explanation)

        cards = quiz_service._generate_fallback_flashcards("Algorithms Foundations", content, card_count=3)
        self.assertEqual(len(cards), 3)
        for c in cards:
            self.assertIn("front", c)
            self.assertIn("back", c)
            self.assertIn("category", c)

        print("  [PASS] Rule-based fallback generator produces valid 4-option Qs and flashcards from text")

    def test_08_e2e_quiz_and_flashcard_generation_api(self):
        print("\n[TEST 5.8] E2E REST API Quiz & Flashcard Generation from Source Material")
        # 1. Test POST /api/quizzes/generate from PDF
        res_quiz_pdf = self.client.post(
            "/api/quizzes/generate",
            json={
                "source_type": "pdf",
                "document_id": "doc-1",
                "question_count": 4,
                "difficulty": "Medium",
            },
        )
        self.assertEqual(res_quiz_pdf.status_code, 201)
        quiz_data = res_quiz_pdf.json()
        self.assertIn("id", quiz_data)
        self.assertGreaterEqual(len(quiz_data["questions"]), 3)
        self.assertEqual(len(quiz_data["questions"][0]["options"]), 4)
        print(f"  [PASS] POST /api/quizzes/generate created quiz '{quiz_data['title']}' with {len(quiz_data['questions'])} questions")

        # 2. Test POST /api/flashcards/generate from PDF
        res_flash_pdf = self.client.post(
            "/api/flashcards/generate",
            json={
                "source_type": "pdf",
                "document_id": "doc-1",
                "card_count": 5,
            },
        )
        self.assertEqual(res_flash_pdf.status_code, 201)
        deck_data = res_flash_pdf.json()
        self.assertIn("id", deck_data)
        self.assertGreaterEqual(len(deck_data["cards"]), 3)
        print(f"  [PASS] POST /api/flashcards/generate created deck '{deck_data['title']}' with {len(deck_data['cards'])} cards")

        # 3. Test POST /api/flashcards/generate from YouTube with fallback
        res_flash_yt = self.client.post(
            "/api/flashcards/generate",
            json={
                "source_type": "youtube",
                "video_url": "https://www.youtube.com/watch?v=OQ5jsbhAv_M",
                "card_count": 4,
            },
        )
        self.assertEqual(res_flash_yt.status_code, 201)
        yt_deck = res_flash_yt.json()
        self.assertIn("id", yt_deck)
        self.assertGreaterEqual(len(yt_deck["cards"]), 3)
        print(f"  [PASS] POST /api/flashcards/generate from YouTube succeeded with {len(yt_deck['cards'])} cards")


if __name__ == "__main__":
    unittest.main(verbosity=2)

