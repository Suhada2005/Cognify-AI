import os
import sys
import unittest
from datetime import datetime, timezone
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath("."))
from backend.app.main import app
from backend.app.services.quiz_service import quiz_service


class TestPhase5EndToEndFull(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        print("\n=======================================================")
        print("RUNNING COMPLETE PHASE 5 E2E INTEGRATION SUITE")
        print("=======================================================\n")

    def test_01_quiz_generation_pdf_and_youtube(self):
        print("\n[E2E 1] Generating Quizzes from PDF (doc-1) and YouTube")
        
        # PDF Generation
        res_pdf = self.client.post(
            "/api/quizzes/generate",
            json={
                "source_type": "pdf",
                "document_id": "doc-1",
                "question_count": 5,
                "difficulty": "Hard",
            },
        )
        self.assertEqual(res_pdf.status_code, 201)
        pdf_quiz = res_pdf.json()
        self.assertIn("id", pdf_quiz)
        self.assertEqual(pdf_quiz["difficulty"], "Hard")
        self.assertGreaterEqual(len(pdf_quiz["questions"]), 3)
        self.assertEqual(len(pdf_quiz["questions"][0]["options"]), 4)
        print(f"  [PASS] Quiz generated from PDF: '{pdf_quiz['title']}' ({len(pdf_quiz['questions'])} Qs)")

        # YouTube Generation
        res_yt = self.client.post(
            "/api/quizzes/generate",
            json={
                "source_type": "youtube",
                "video_url": "https://www.youtube.com/watch?v=OQ5jsbhAv_M",
                "question_count": 4,
                "difficulty": "Medium",
            },
        )
        self.assertEqual(res_yt.status_code, 201)
        yt_quiz = res_yt.json()
        self.assertIn("id", yt_quiz)
        self.assertGreaterEqual(len(yt_quiz["questions"]), 3)
        print(f"  [PASS] Quiz generated from YouTube: '{yt_quiz['title']}' ({len(yt_quiz['questions'])} Qs)")

    def test_02_quiz_submission_scoring_and_explanations(self):
        print("\n[E2E 2] Testing Quiz Submission, Scoring & Explanations")
        quizzes_res = self.client.get("/api/quizzes")
        self.assertEqual(quizzes_res.status_code, 200)
        quizzes = quizzes_res.json()
        target_quiz = quizzes[0]
        quiz_id = target_quiz["id"]

        # Submit answers: answer question 0 correctly, rest differently
        selected = {}
        for idx, q in enumerate(target_quiz["questions"]):
            if idx == 0:
                selected[idx] = q["correct_index"]
            else:
                selected[idx] = (q["correct_index"] + 1) % 4

        sub_res = self.client.post(
            f"/api/quizzes/{quiz_id}/submit",
            json={"selected_answers": selected},
        )
        self.assertEqual(sub_res.status_code, 200)
        result = sub_res.json()

        self.assertEqual(result["quiz_id"], quiz_id)
        self.assertEqual(result["correct_count"], 1)
        self.assertIn("score_percentage", result)
        self.assertIn("review", result)
        self.assertEqual(len(result["review"]), len(target_quiz["questions"]))

        # Verify explanations and citations exist
        first_rev = result["review"][0]
        self.assertTrue(first_rev["is_correct"])
        self.assertTrue(bool(first_rev["explanation"]))
        print(f"  [PASS] Quiz submitted & scored: {result['correct_count']}/{result['total_questions']} ({result['score_percentage']}%)")
        print(f"  [PASS] Explanation verified: {first_rev['explanation'][:60]}... Citation: {first_rev.get('citation')}")

    def test_03_flashcards_generation_and_spaced_repetition(self):
        print("\n[E2E 3] Testing Flashcard Deck Generation & SM-2 Spaced Repetition")
        
        # 1. Generate new flashcards deck
        deck_res = self.client.post(
            "/api/flashcards/generate",
            json={
                "source_type": "pdf",
                "document_id": "doc-3",
                "card_count": 4,
            },
        )
        self.assertEqual(deck_res.status_code, 201)
        deck = deck_res.json()
        deck_id = deck["id"]
        cards = deck["cards"]
        self.assertGreaterEqual(len(cards), 3)
        print(f"  [PASS] Flashcard Deck generated: '{deck['title']}' with {len(cards)} cards")

        # 2. Test Spaced Repetition Rating 1 ('Again / Hard')
        card_id = cards[0]["id"]
        rev1 = self.client.post("/api/flashcards/review", json={"card_id": card_id, "rating": 1})
        self.assertEqual(rev1.status_code, 200)
        c1 = rev1.json()
        self.assertEqual(c1["interval_days"], 1)
        self.assertEqual(c1["mastery_level"], "learning")
        print(f"  [PASS] SM-2 Rating 1 (Hard): Interval reset to {c1['interval_days']} day, mastery='{c1['mastery_level']}'")

        # 3. Test Spaced Repetition Rating 2 ('Good / Recalled')
        rev2 = self.client.post("/api/flashcards/review", json={"card_id": card_id, "rating": 2})
        self.assertEqual(rev2.status_code, 200)
        c2 = rev2.json()
        self.assertGreaterEqual(c2["interval_days"], 1)
        print(f"  [PASS] SM-2 Rating 2 (Good): Interval advanced to {c2['interval_days']} days, repetitions={c2['repetition_count']}")

        # 4. Test Spaced Repetition Rating 3 ('Easy / Mastered')
        rev3 = self.client.post("/api/flashcards/review", json={"card_id": card_id, "rating": 3})
        self.assertEqual(rev3.status_code, 200)
        c3 = rev3.json()
        self.assertEqual(c3["mastery_level"], "mastered")
        self.assertGreaterEqual(c3["interval_days"], 3)
        print(f"  [PASS] SM-2 Rating 3 (Easy): Interval advanced to {c3['interval_days']} days, mastery='{c3['mastery_level']}'")

    def test_04_due_cards_and_retention_summary_metrics(self):
        print("\n[E2E 4] Testing Due Cards Queue & Retention Analytics")
        due_res = self.client.get("/api/flashcards/due")
        self.assertEqual(due_res.status_code, 200)
        due_cards = due_res.json()
        self.assertIsInstance(due_cards, list)
        print(f"  [PASS] Due queue returned {len(due_cards)} cards scheduled for review")

        metrics_res = self.client.get("/api/quizzes/summary/metrics")
        self.assertEqual(metrics_res.status_code, 200)
        metrics = metrics_res.json()
        self.assertIn("total_cards", metrics)
        self.assertIn("due_today_count", metrics)
        self.assertIn("mastered_count", metrics)
        self.assertIn("average_quiz_score", metrics)
        self.assertIn("recent_attempts", metrics)
        print(f"  [PASS] Retention Summary: Total Cards={metrics['total_cards']}, Due Today={metrics['due_today_count']}, Mastered={metrics['mastered_count']}, Avg Score={metrics['average_quiz_score']}%")


if __name__ == "__main__":
    unittest.main(verbosity=2)
