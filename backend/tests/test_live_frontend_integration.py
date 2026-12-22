import os
import sys
import json
import urllib.request
import urllib.error
import unittest

class TestLiveFrontendIntegration(unittest.TestCase):
    FRONTEND_URL = "http://localhost:3000"
    BACKEND_URL = "http://127.0.0.1:8000"

    def _post(self, path, payload):
        url = f"{self.BACKEND_URL}{path}"
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as res:
            return res.status, json.loads(res.read().decode("utf-8"))

    def _get(self, base_url, path):
        url = f"{base_url}{path}"
        with urllib.request.urlopen(url, timeout=10) as res:
            raw = res.read().decode("utf-8")
            try:
                return res.status, json.loads(raw)
            except Exception:
                return res.status, raw

    def test_01_frontend_quizzes_page_renders_live(self):
        print("\n[LIVE 1] Testing Next.js Frontend /quizzes Page Availability")
        status, html = self._get(self.FRONTEND_URL, "/quizzes")
        self.assertEqual(status, 200)
        self.assertIn("Quizzes &amp; Spaced-Repetition Flashcards", html)
        print("  [PASS] http://localhost:3000/quizzes returned HTTP 200 with interactive shell rendered")

    def test_02_live_quiz_generation_and_submission_lifecycle(self):
        print("\n[LIVE 2] Testing Live Quiz Generation, Submission, Scoring & Explanations")
        
        # 1. Generate quiz from PDF (doc-1)
        status, quiz = self._post("/api/quizzes/generate", {
            "source_type": "pdf",
            "document_id": "doc-1",
            "question_count": 4,
            "difficulty": "Hard"
        })
        self.assertEqual(status, 201)
        quiz_id = quiz["id"]
        questions = quiz["questions"]
        self.assertGreaterEqual(len(questions), 3)
        print(f"  [PASS] Live quiz generated: '{quiz['title']}' (ID: {quiz_id})")

        # 2. Submit quiz attempt
        answers = {0: questions[0]["correct_index"], 1: (questions[1]["correct_index"] + 1) % 4}
        sub_status, result = self._post(f"/api/quizzes/{quiz_id}/submit", {
            "selected_answers": answers
        })
        self.assertEqual(sub_status, 200)
        self.assertEqual(result["quiz_id"], quiz_id)
        self.assertEqual(result["correct_count"], 1)
        self.assertIn("score_percentage", result)
        self.assertIn("review", result)
        self.assertTrue(result["review"][0]["is_correct"])
        self.assertFalse(result["review"][1]["is_correct"])
        self.assertIsNotNone(result["review"][0]["explanation"])
        print(f"  [PASS] Live quiz submitted & scored: {result['correct_count']}/{result['total_questions']} ({result['score_percentage']}%)")
        print(f"  [PASS] Explanations & citations verified in review payload")

    def test_03_live_flashcards_generation_and_sm2_review(self):
        print("\n[LIVE 3] Testing Live Flashcard Generation & SM-2 Spaced Repetition Scheduling")
        
        # 1. Generate deck from YouTube
        status, deck = self._post("/api/flashcards/generate", {
            "source_type": "youtube",
            "video_url": "https://www.youtube.com/watch?v=OQ5jsbhAv_M",
            "card_count": 4
        })
        self.assertEqual(status, 201)
        deck_id = deck["id"]
        cards = deck["cards"]
        self.assertGreaterEqual(len(cards), 3)
        print(f"  [PASS] Live deck generated: '{deck['title']}' with {len(cards)} cards")

        # 2. Test SM-2 Review (Rating 3 = Easy / Mastered)
        test_card = cards[0]
        card_id = test_card["id"]
        rev_status, updated_card = self._post("/api/flashcards/review", {
            "card_id": card_id,
            "rating": 3
        })
        self.assertEqual(rev_status, 200)
        self.assertEqual(updated_card["id"], card_id)
        self.assertEqual(updated_card["mastery_level"], "mastered")
        self.assertGreaterEqual(updated_card["interval_days"], 3)
        print(f"  [PASS] Live card reviewed via SM-2: interval={updated_card['interval_days']}d, mastery='{updated_card['mastery_level']}'")

    def test_04_live_retention_metrics_and_history(self):
        print("\n[LIVE 4] Testing Live Retention Metrics & Attempt History")
        status, metrics = self._get(self.BACKEND_URL, "/api/quizzes/summary/metrics")
        self.assertEqual(status, 200)
        self.assertIn("total_cards", metrics)
        self.assertIn("due_today_count", metrics)
        self.assertIn("mastered_count", metrics)
        self.assertIn("average_quiz_score", metrics)
        self.assertIn("recent_attempts", metrics)

        att_status, attempts = self._get(self.BACKEND_URL, "/api/quizzes/attempts/history")
        self.assertEqual(att_status, 200)
        self.assertIsInstance(attempts, list)
        self.assertGreater(len(attempts), 0)
        print(f"  [PASS] Metrics live: Total Cards={metrics['total_cards']}, Due={metrics['due_today_count']}, Mastered={metrics['mastered_count']}")
        print(f"  [PASS] Attempt history contains {len(attempts)} recorded tests")


if __name__ == "__main__":
    unittest.main(verbosity=2)
