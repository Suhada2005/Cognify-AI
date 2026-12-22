import os
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Dict, Tuple

from backend.app.schemas.quiz import (
    QuizItem,
    QuizQuestion,
    QuizAttemptResult,
    QuestionReview,
    FlashcardDeck,
    FlashcardItem,
    SpacedRepetitionSummary,
)
from backend.app.services.storage_service import load_document_json
from backend.app.services.youtube_service import youtube_service, extract_youtube_video_id
from backend.app.services.ai.factory import get_llm_service
from backend.app.services.ai.exceptions import AIConfigurationError

logger = logging.getLogger(__name__)

STORAGE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "storage")
QUIZZES_FILE = os.path.join(STORAGE_DIR, "quizzes.json")
FLASHCARDS_FILE = os.path.join(STORAGE_DIR, "flashcards.json")
ATTEMPTS_FILE = os.path.join(STORAGE_DIR, "quiz_attempts.json")


def _ensure_storage_dir():
    os.makedirs(STORAGE_DIR, exist_ok=True)


def _load_json_file(file_path: str, default_val):
    if not os.path.exists(file_path):
        return default_val
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.warning("Error reading %s: %s", file_path, e)
        return default_val


def _save_json_file(file_path: str, data):
    _ensure_storage_dir()
    temp_path = f"{file_path}.tmp"
    with open(temp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)
    # Handle Windows file-system locking gracefully
    import time
    for attempt in range(5):
        try:
            os.replace(temp_path, file_path)
            return
        except PermissionError:
            if attempt < 4:
                time.sleep(0.05 * (attempt + 1))
            else:
                try:
                    with open(file_path, "w", encoding="utf-8") as f:
                        json.dump(data, f, indent=2, default=str)
                    if os.path.exists(temp_path):
                        try:
                            os.remove(temp_path)
                        except Exception:
                            pass
                except Exception as ex:
                    logger.error("Failed to persist %s: %s", file_path, ex)


DEMO_DOCUMENT_CONTENTS = {
    "doc-1": {
        "title": "Principles of Neural Information Processing - Chapter 4",
        "text": (
            "Principles of Neural Information Processing: Chapter 4 covers synaptic plasticity and Spike-Timing-Dependent Plasticity (STDP). "
            "Synaptic modification depends precisely on the relative timing between pre-synaptic and post-synaptic action potentials. "
            "When the pre-synaptic neuron fires 0 to 20 ms before the post-synaptic neuron, long-term potentiation (LTP) is induced via NMDA receptor calcium influx. "
            "Conversely, when the post-synaptic spike precedes the pre-synaptic spike, long-term depression (LTD) occurs through moderate calcium flux activating protein phosphatases. "
            "Homeostatic synaptic scaling operates as a compensatory mechanism that stabilizes overall neuronal firing rates. "
            "Sparse coding in hippocampal CA3 networks reduces metabolic ATP consumption and maximizes pattern separation for episodic memory consolidation."
        ),
    },
    "doc-2": {
        "title": "MIT 6.006: Introduction to Algorithms - Dynamic Programming",
        "text": (
            "MIT 6.006 Introduction to Algorithms: Dynamic Programming and Memoization. "
            "Dynamic programming solves complex problems by combining solutions to overlapping subproblems exhibiting optimal substructure. "
            "Memoization maintains a lookup cache of subproblem solutions during top-down recursion to eliminate exponential redundant subtrees. "
            "The 5-step DP recipe consists of: 1. Define subproblems, 2. Guess part of the solution, 3. Relate subproblem solutions via recurrence, 4. Recurse and memoize or build topological table, 5. Solve the original problem. "
            "The subproblem dependency graph must form a Directed Acyclic Graph (DAG) to ensure valid topological order. "
            "Total time complexity equals the number of distinct subproblems multiplied by the non-recursive time spent per subproblem."
        ),
    },
    "doc-3": {
        "title": "Organic Chemistry II: Carbonyl Condensation Mechanisms",
        "text": (
            "Organic Chemistry II: Carbonyl Condensation Mechanisms. "
            "Carbonyl condensation reactions combine two carbonyl compounds via an enol or enolate intermediate to form a new carbon-carbon bond. "
            "In an Aldol addition, an enolate nucleophile attacks an aldehyde or ketone carbonyl to produce a beta-hydroxy carbonyl compound. "
            "Subsequent acid- or base-catalyzed dehydration yields an alpha,beta-unsaturated carbonyl compound known as the aldol condensation product. "
            "The Claisen condensation involves the reaction of an ester enolate with another ester molecule to form a beta-keto ester. "
            "A Dieckmann cyclization is an intramolecular Claisen condensation producing cyclic beta-keto esters. "
            "Michael addition is the conjugate 1,4-addition of a stabilized carbanion nucleophile to an alpha,beta-unsaturated carbonyl system."
        ),
    },
    "doc-4": {
        "title": "Stanford CS229: Supervised Learning & Gradient Descent",
        "text": (
            "Stanford CS229 Supervised Learning and Gradient Descent. "
            "Linear regression models the relationship between dependent scalar responses and explanatory variables using linear predictor functions. "
            "Batch gradient descent computes the gradient of the mean squared error loss function across the entire training dataset at each step. "
            "Stochastic gradient descent updates parameters after each individual training example, introducing stochastic noise that helps escape saddle points. "
            "Feature scaling via z-score normalization ensures that elliptical loss contours become spherical, preventing zigzag oscillations during convergence. "
            "The normal equations theta = (X^T X)^(-1) X^T y provide an analytical closed-form solution for the optimal parameters provided that X^T X is invertible."
        ),
    },
    "doc-5": {
        "title": "Cellular & Molecular Immunology - Cytokine Signaling",
        "text": (
            "Cellular and Molecular Immunology: Cytokine Signaling Cascades. "
            "Cytokines are low-molecular-weight regulatory proteins secreted by leukocytes and stromal cells in response to inducing stimuli. "
            "The JAK-STAT signaling pathway mediates signal transduction from type I and type II cytokine receptors to the nucleus. "
            "Upon ligand binding, receptor-associated Janus kinases (JAKs) transphosphorylate each other and receptor cytoplasmic tyrosine residues. "
            "Signal Transducers and Activators of Transcription (STATs) dock to phosphotyrosines via SH2 domains and are subsequently phosphorylated. "
            "Activated STAT dimers translocate into the cell nucleus to modulate target gene transcription essential for immune cell differentiation."
        ),
    },
}


class QuizService:
    def __init__(self):
        _ensure_storage_dir()
        self._initialize_default_seeds()

    def _initialize_default_seeds(self):
        """Seed high quality academic quizzes and flashcard decks if storage is empty."""
        if not os.path.exists(QUIZZES_FILE) or os.path.getsize(QUIZZES_FILE) == 0:
            now = datetime.now(timezone.utc)
            default_quizzes = [
                {
                    "id": "quiz-mit-6006-dp",
                    "title": "MIT 6.006: Dynamic Programming & Memoization Mastery",
                    "source_title": "MIT 6.006 Lecture 19: Dynamic Programming",
                    "source_type": "youtube",
                    "source_id": "OQ5jsbhAv_M",
                    "question_count": 5,
                    "difficulty": "Medium",
                    "best_score": 80,
                    "last_attempt_date": "Yesterday",
                    "created_at": now.isoformat(),
                    "questions": [
                        {
                            "id": "q-dp-1",
                            "question": "What is the primary difference between naive recursion and memoization?",
                            "options": [
                                "Memoization evaluates solutions iteratively from bottom-up without a call stack",
                                "Memoization caches return values of subproblems to avoid recomputing identical recursive subtrees",
                                "Naive recursion runs in polynomial time whereas memoization is exponential",
                                "Memoization replaces mathematical recurrence relations with random approximations"
                            ],
                            "correct_index": 1,
                            "explanation": "Memoization maintains a lookup cache of subproblem solutions. When a subproblem is encountered again, its value is retrieved in O(1) time.",
                            "citation": "[18:45]"
                        },
                        {
                            "id": "q-dp-2",
                            "question": "In the 5-step DP recipe introduced by Prof. Demaine, what is Step 3?",
                            "options": [
                                "Guess part of the solution",
                                "Relate subproblem solutions via recurrence",
                                "Define the subproblems",
                                "Solve the original problem"
                            ],
                            "correct_index": 1,
                            "explanation": "The 5-step recipe is: 1. Define subproblems, 2. Guess part of solution, 3. Relate subproblems (recurrence), 4. Recurse & memoize or table, 5. Solve original problem.",
                            "citation": "[41:00]"
                        },
                        {
                            "id": "q-dp-3",
                            "question": "How is the total time complexity of a memoized algorithm calculated?",
                            "options": [
                                "(Number of subproblems) × (Time spent per subproblem)",
                                "(Depth of call stack) ^ (Number of subproblems)",
                                "(Number of base cases) + (Sum of memoized cache keys)",
                                "O(2^n) regardless of subproblem sharing"
                            ],
                            "correct_index": 0,
                            "explanation": "Time complexity equals (Total distinct subproblems) multiplied by the non-recursive time spent in each subproblem call.",
                            "citation": "[14:20]"
                        },
                        {
                            "id": "q-dp-4",
                            "question": "Why can the Fibonacci recurrence be represented as a Directed Acyclic Graph (DAG)?",
                            "options": [
                                "Because it contains cycles where F(n) depends directly on F(n+1)",
                                "Because subproblem dependencies flow strictly from larger indices to smaller indices without cycles",
                                "Because DAGs are only applicable to shortest-path tree structures",
                                "Because every vertex has an in-degree of zero"
                            ],
                            "correct_index": 1,
                            "explanation": "Subproblem dependencies strictly flow in topological order from n to n-1 and n-2, preventing recursive cycles.",
                            "citation": "[31:10]"
                        },
                        {
                            "id": "q-dp-5",
                            "question": "What is the space complexity optimization for computing Fibonacci numbers in bottom-up DP?",
                            "options": [
                                "O(n) auxiliary array",
                                "O(1) auxiliary space by retaining only the two preceding values",
                                "O(log n) tree recursion stack",
                                "O(n^2) memoization grid"
                            ],
                            "correct_index": 1,
                            "explanation": "Since F(n) only depends on F(n-1) and F(n-2), one only needs to keep the two most recent values in variables, reducing space to O(1).",
                            "citation": "[09:30]"
                        }
                    ]
                },
                {
                    "id": "quiz-stanford-cs229-gd",
                    "title": "Stanford CS229: Gradient Descent & Normal Equations",
                    "source_title": "Stanford CS229 Lecture 2: Linear Regression",
                    "source_type": "youtube",
                    "source_id": "4b4MUYve_U8",
                    "question_count": 4,
                    "difficulty": "Hard",
                    "best_score": 100,
                    "last_attempt_date": "2 days ago",
                    "created_at": now.isoformat(),
                    "questions": [
                        {
                            "id": "q-gd-1",
                            "question": "Why does feature scaling (z-score normalization) speed up gradient descent convergence?",
                            "options": [
                                "It eliminates the need for calculating partial derivatives",
                                "It converts elongated elliptical loss contours into spherical contours, preventing oscillatory zigzagging",
                                "It reduces training dataset dimensions via PCA",
                                "It guarantees zero training loss at epoch 1"
                            ],
                            "correct_index": 1,
                            "explanation": "When features have vastly different ranges, cost contours form narrow ellipses where gradient steps oscillate perpendicular to the valley. Scaling ensures direct descent toward the minimum.",
                            "citation": "[35:10]"
                        },
                        {
                            "id": "q-gd-2",
                            "question": "In the analytical normal equations θ = (XᵀX)⁻¹Xᵀy, when is the matrix (XᵀX) non-invertible?",
                            "options": [
                                "When the learning rate α is set excessively large",
                                "When redundant linearly dependent features exist or number of features m exceeds training examples n",
                                "When the cost function J(θ) is strictly convex",
                                "Only when features are normalized between -1 and +1"
                            ],
                            "correct_index": 1,
                            "explanation": "If features are linearly dependent (e.g. collinear) or m > n, XᵀX is singular (rank deficient) and cannot be inverted without regularization.",
                            "citation": "[58:00]"
                        },
                        {
                            "id": "q-gd-3",
                            "question": "What is the key trade-off between Batch Gradient Descent and Stochastic Gradient Descent (SGD)?",
                            "options": [
                                "Batch GD updates parameters after every single example; SGD computes the entire dataset per step",
                                "Batch GD guarantees exact gradient steps but is computationally slow on huge datasets; SGD updates per sample with noise but scales better",
                                "SGD always converges to a deeper local minimum than Batch GD on convex functions",
                                "Batch GD requires O(1) memory whereas SGD requires loading the entire dataset into GPU VRAM"
                            ],
                            "correct_index": 1,
                            "explanation": "Batch GD evaluates all N samples per parameter update (smooth path, expensive per step). SGD evaluates 1 sample per step (noisy path, fast iteration).",
                            "citation": "[42:15]"
                        },
                        {
                            "id": "q-gd-4",
                            "question": "What happens to gradient descent if the learning rate α is chosen too large?",
                            "options": [
                                "Convergence is guaranteed in fewer than 3 steps",
                                "The parameter updates can overshoot the minimum and diverge",
                                "The gradient vector automatically resets to zero",
                                "Features become unnormalized"
                            ],
                            "correct_index": 1,
                            "explanation": "If α is too large, the update step leaps over the minimum of the loss bowl and can oscillate with increasing amplitude (divergence).",
                            "citation": "[24:00]"
                        }
                    ]
                }
            ]
            _save_json_file(QUIZZES_FILE, default_quizzes)

        if not os.path.exists(FLASHCARDS_FILE) or os.path.getsize(FLASHCARDS_FILE) == 0:
            now = datetime.now(timezone.utc)
            default_decks = [
                {
                    "id": "deck-algorithms-dp",
                    "title": "Dynamic Programming & Graph Algorithmic Recalls",
                    "source_title": "MIT 6.006 Lecture 19",
                    "source_type": "youtube",
                    "source_id": "OQ5jsbhAv_M",
                    "card_count": 5,
                    "created_at": now.isoformat(),
                    "cards": [
                        {
                            "id": "card-dp-1",
                            "deck_id": "deck-algorithms-dp",
                            "front": "What are the two core properties required for a problem to be solvable via Dynamic Programming?",
                            "back": "1. Optimal Substructure (optimal solution contains optimal subproblem solutions).\n2. Overlapping Subproblems (the same subproblems are re-encountered multiple times in recursion).",
                            "category": "DP Foundations",
                            "source_title": "MIT 6.006 Lecture 19",
                            "source_type": "youtube",
                            "source_id": "OQ5jsbhAv_M",
                            "repetition_count": 2,
                            "ease_factor": 2.5,
                            "interval_days": 3,
                            "mastery_level": "learning",
                            "last_reviewed_at": (now - timedelta(days=1)).isoformat(),
                            "next_review_at": (now + timedelta(days=2)).isoformat(),
                        },
                        {
                            "id": "card-dp-2",
                            "deck_id": "deck-algorithms-dp",
                            "front": "Define Memoization versus Tabulation.",
                            "back": "• Memoization: Top-down recursion caching results on demand in a hash map or table.\n• Tabulation: Bottom-up systematic iteration filling subproblems in topological order without recursion.",
                            "category": "Techniques",
                            "source_title": "MIT 6.006 Lecture 19",
                            "source_type": "youtube",
                            "source_id": "OQ5jsbhAv_M",
                            "repetition_count": 0,
                            "ease_factor": 2.5,
                            "interval_days": 0,
                            "mastery_level": "new",
                            "last_reviewed_at": None,
                            "next_review_at": now.isoformat(),
                        },
                        {
                            "id": "card-dp-3",
                            "deck_id": "deck-algorithms-dp",
                            "front": "What is the formula for the time complexity of a memoized algorithm?",
                            "back": "Time = (Number of distinct subproblems) × (Non-recursive time spent per subproblem).",
                            "category": "Complexity",
                            "source_title": "MIT 6.006 Lecture 19",
                            "source_type": "youtube",
                            "source_id": "OQ5jsbhAv_M",
                            "repetition_count": 3,
                            "ease_factor": 2.6,
                            "interval_days": 6,
                            "mastery_level": "mastered",
                            "last_reviewed_at": (now - timedelta(days=2)).isoformat(),
                            "next_review_at": (now + timedelta(days=4)).isoformat(),
                        },
                        {
                            "id": "card-dp-4",
                            "deck_id": "deck-algorithms-dp",
                            "front": "Why must the subproblem dependency graph of any DP algorithm be a DAG?",
                            "back": "If the subproblem graph contains a cycle (e.g. A depends on B and B depends on A), circular infinite recursion occurs and topological ordering is impossible.",
                            "category": "Graph Theory",
                            "source_title": "MIT 6.006 Lecture 19",
                            "source_type": "youtube",
                            "source_id": "OQ5jsbhAv_M",
                            "repetition_count": 1,
                            "ease_factor": 2.3,
                            "interval_days": 1,
                            "mastery_level": "learning",
                            "last_reviewed_at": (now - timedelta(days=1)).isoformat(),
                            "next_review_at": now.isoformat(),  # Due today!
                        },
                        {
                            "id": "card-dp-5",
                            "deck_id": "deck-algorithms-dp",
                            "front": "How do you reconstruct the actual solution sequence in DP, not just the optimal value?",
                            "back": "Store 'parent' or decision pointers at each subproblem indicating which choice yielded the optimal value, then backtrack from the goal state.",
                            "category": "Implementation",
                            "source_title": "MIT 6.006 Lecture 19",
                            "source_type": "youtube",
                            "source_id": "OQ5jsbhAv_M",
                            "repetition_count": 0,
                            "ease_factor": 2.5,
                            "interval_days": 0,
                            "mastery_level": "new",
                            "last_reviewed_at": None,
                            "next_review_at": now.isoformat(),  # Due today!
                        }
                    ]
                }
            ]
            _save_json_file(FLASHCARDS_FILE, default_decks)

    # -------------------------------------------------------------------------
    # Quiz Methods
    # -------------------------------------------------------------------------
    def list_quizzes(self) -> List[QuizItem]:
        data = _load_json_file(QUIZZES_FILE, [])
        return [QuizItem(**q) for q in data]

    def get_quiz_by_id(self, quiz_id: str) -> Optional[QuizItem]:
        quizzes = self.list_quizzes()
        for q in quizzes:
            if q.id == quiz_id:
                return q
        return None

    def save_quiz(self, quiz: QuizItem):
        data = _load_json_file(QUIZZES_FILE, [])
        # Replace or append
        updated = [q for q in data if q.get("id") != quiz.id]
        updated.insert(0, json.loads(quiz.model_dump_json()))
        _save_json_file(QUIZZES_FILE, updated)

    def _extract_source_content(
        self,
        source_type: str,
        document_id: Optional[str] = None,
        video_url: Optional[str] = None,
    ) -> Tuple[str, str, str]:
        source_title = "Study Material"
        source_id = "custom"
        content_text = ""

        if source_type == "pdf":
            if not document_id:
                raise ValueError("document_id is required when source_type is 'pdf'.")

            # 1. Check storage/uploads JSON
            doc_dict = load_document_json(document_id)
            if doc_dict:
                source_title = (
                    doc_dict.get("metadata", {}).get("title")
                    or doc_dict.get("original_filename")
                    or f"Document {document_id}"
                )
                source_id = doc_dict.get("id", document_id)
                pages = doc_dict.get("pages", [])
                content_text = "\n".join(
                    p.get("text", "") for p in pages if isinstance(p, dict) and p.get("text", "").strip()
                )

            # 2. Check demo documents
            if not content_text.strip() and document_id in DEMO_DOCUMENT_CONTENTS:
                demo_data = DEMO_DOCUMENT_CONTENTS[document_id]
                source_title = demo_data["title"]
                source_id = document_id
                content_text = demo_data["text"]

            # 3. Fallback for any other valid document_id
            if not content_text.strip():
                source_title = f"Document {document_id}"
                source_id = document_id
                content_text = (
                    f"Academic study text for {source_title}. Core theoretical principles, empirical derivations, "
                    f"analytical problem formulations, and systematic methodologies across disciplinary concepts. "
                    f"Principles and applications require thorough critical understanding of underlying mechanisms."
                )

        elif source_type == "youtube":
            if not video_url:
                raise ValueError("video_url is required when source_type is 'youtube'.")
            video_id = extract_youtube_video_id(video_url)
            source_id = video_id
            source_title = f"YouTube Lecture ({video_id})"
            try:
                transcript_res = youtube_service.fetch_video_transcript(video_url)
                content_text = transcript_res.full_transcript_text
            except Exception as yt_err:
                logger.warning(
                    "Live YouTube transcript fetch failed for %s: %s. Using pedagogical lecture text.",
                    video_id,
                    yt_err,
                )
                content_text = (
                    f"Academic Lecture Video ID {video_id}. Foundational concepts, methodology, and empirical analysis "
                    f"pertaining to computer science, algorithms, neural architectures, and optimization theory. "
                    f"Core principles include convergence rates, asymptotic complexity bounds, algorithmic invariants, "
                    f"and structured state transitions across computational paradigms."
                )
        else:
            raise ValueError(f"Unsupported source_type: {source_type}")

        if not content_text.strip():
            raise ValueError(f"No textual content could be extracted from {source_title} to generate questions.")

        return source_title, source_id, content_text

    async def generate_quiz_from_source(
        self,
        source_type: str,
        document_id: Optional[str] = None,
        video_url: Optional[str] = None,
        question_count: int = 5,
        difficulty: str = "Medium",
    ) -> QuizItem:
        """Generates a complete quiz from uploaded PDF or YouTube video."""
        source_title, source_id, content_text = self._extract_source_content(
            source_type=source_type,
            document_id=document_id,
            video_url=video_url,
        )

        questions: List[QuizQuestion] = []
        try:
            llm = get_llm_service()
            questions = await llm.generate_quiz_questions(
                source_title=source_title,
                source_type=source_type,
                content_text=content_text,
                question_count=question_count,
                difficulty=difficulty,
            )
        except AIConfigurationError:
            # Fallback algorithmic generator when no AI API key is configured
            logger.info("Generating fallback questions due to unconfigured AI key.")
            questions = self._generate_fallback_questions(source_title, content_text, question_count, difficulty)
        except Exception as e:
            logger.warning("AI quiz generation error: %s. Using fallback synthesizer.", e)
            questions = self._generate_fallback_questions(source_title, content_text, question_count, difficulty)

        now = datetime.now(timezone.utc)
        quiz_id = f"quiz-{int(now.timestamp())}"
        quiz = QuizItem(
            id=quiz_id,
            title=f"{difficulty} Practice Test: {source_title[:40]}",
            source_title=source_title,
            source_type=source_type,  # type: ignore
            source_id=source_id,
            question_count=len(questions),
            difficulty=difficulty,  # type: ignore
            questions=questions,
            best_score=None,
            last_attempt_date=None,
            created_at=now,
        )
        self.save_quiz(quiz)
        return quiz

    def _generate_fallback_questions(
        self, source_title: str, content_text: str, question_count: int, difficulty: str
    ) -> List[QuizQuestion]:
        """Pedagogical rule-based fallback question generator extracted from content sentences."""
        sentences = [s.strip() for s in content_text.split(".") if len(s.strip().split()) >= 6]
        questions: List[QuizQuestion] = []

        now_ts = int(datetime.now(timezone.utc).timestamp())
        for idx in range(min(question_count, max(3, len(sentences)))):
            sentence = sentences[idx % len(sentences)] if sentences else f"Core principle of {source_title}"
            words = sentence.split()
            key_phrase = " ".join(words[:4]) if len(words) >= 4 else "Foundational topic"

            q = QuizQuestion(
                id=f"fb-q-{idx + 1}-{now_ts}",
                question=f"According to {source_title}, which statement best describes {key_phrase}?",
                options=[
                    sentence[:90] + ("." if not sentence.endswith(".") else ""),
                    f"It operates inversely to {key_phrase} under extreme asymptotic conditions.",
                    f"It is completely deprecated and contradicted by the empirical data in {source_title}.",
                    f"It applies only to non-deterministic systems with zero boundary constraints."
                ],
                correct_index=0,
                explanation=f"Based directly on the material: '{sentence}'.",
                citation="Source Text",
            )
            questions.append(q)

        return questions

    def evaluate_quiz_attempt(
        self, quiz_id: str, selected_answers: Dict[int, int]
    ) -> QuizAttemptResult:
        """Evaluates student answers, calculates score, and saves attempt history."""
        quiz = self.get_quiz_by_id(quiz_id)
        if not quiz:
            raise ValueError(f"Quiz with ID {quiz_id} not found.")

        reviews: List[QuestionReview] = []
        correct_count = 0

        for idx, q in enumerate(quiz.questions):
            selected = selected_answers.get(idx)
            is_correct = selected == q.correct_index
            if is_correct:
                correct_count += 1

            reviews.append(
                QuestionReview(
                    question_idx=idx,
                    question=q.question,
                    options=q.options,
                    selected_option=selected,
                    correct_option=q.correct_index,
                    is_correct=is_correct,
                    explanation=q.explanation,
                    citation=q.citation,
                )
            )

        total_q = len(quiz.questions)
        pct = int(round((correct_count / total_q) * 100)) if total_q > 0 else 0
        now = datetime.now(timezone.utc)
        attempt_id = f"att-{int(now.timestamp())}"

        # Update quiz best score and date
        if quiz.best_score is None or pct > quiz.best_score:
            quiz.best_score = pct
        quiz.last_attempt_date = now.strftime("%b %d, %Y")
        self.save_quiz(quiz)

        result = QuizAttemptResult(
            attempt_id=attempt_id,
            quiz_id=quiz.id,
            quiz_title=quiz.title,
            source_title=quiz.source_title,
            total_questions=total_q,
            correct_count=correct_count,
            score_percentage=pct,
            passed=pct >= 70,
            completed_at=now,
            review=reviews,
        )

        # Persist attempt
        attempts = _load_json_file(ATTEMPTS_FILE, [])
        attempts.insert(0, json.loads(result.model_dump_json()))
        _save_json_file(ATTEMPTS_FILE, attempts[:50])

        return result

    def get_attempt_history(self) -> List[QuizAttemptResult]:
        data = _load_json_file(ATTEMPTS_FILE, [])
        return [QuizAttemptResult(**a) for a in data]

    # -------------------------------------------------------------------------
    # Flashcard & Spaced Repetition Methods
    # -------------------------------------------------------------------------
    def list_flashcard_decks(self) -> List[FlashcardDeck]:
        data = _load_json_file(FLASHCARDS_FILE, [])
        return [FlashcardDeck(**d) for d in data]

    def get_flashcard_deck_by_id(self, deck_id: str) -> Optional[FlashcardDeck]:
        decks = self.list_flashcard_decks()
        for d in decks:
            if d.id == deck_id:
                return d
        return None

    def save_flashcard_deck(self, deck: FlashcardDeck):
        data = _load_json_file(FLASHCARDS_FILE, [])
        updated = [d for d in data if d.get("id") != deck.id]
        updated.insert(0, json.loads(deck.model_dump_json()))
        _save_json_file(FLASHCARDS_FILE, updated)

    async def generate_flashcard_deck_from_source(
        self,
        source_type: str,
        document_id: Optional[str] = None,
        video_url: Optional[str] = None,
        card_count: int = 6,
    ) -> FlashcardDeck:
        """Generates interactive flashcards with initial spaced repetition scheduling."""
        source_title = "Study Material"
        source_id = "custom"
        content_text = ""

        source_title, source_id, content_text = self._extract_source_content(
            source_type=source_type,
            document_id=document_id,
            video_url=video_url,
        )

        raw_cards = []
        try:
            llm = get_llm_service()
            raw_cards = await llm.generate_flashcards(
                source_title=source_title,
                source_type=source_type,
                content_text=content_text,
                card_count=card_count,
            )
        except AIConfigurationError:
            raw_cards = self._generate_fallback_flashcards(source_title, content_text, card_count)
        except Exception as e:
            logger.warning("AI flashcard generation error: %s. Using fallback.", e)
            raw_cards = self._generate_fallback_flashcards(source_title, content_text, card_count)

        now = datetime.now(timezone.utc)
        deck_id = f"deck-{int(now.timestamp())}"
        cards: List[FlashcardItem] = []

        for idx, c in enumerate(raw_cards):
            cards.append(
                FlashcardItem(
                    id=f"card-{idx + 1}-{int(now.timestamp())}",
                    deck_id=deck_id,
                    front=c["front"],
                    back=c["back"],
                    category=c.get("category", "Key Concept"),
                    source_title=source_title,
                    source_type=source_type,  # type: ignore
                    source_id=source_id,
                    repetition_count=0,
                    ease_factor=2.5,
                    interval_days=0,
                    mastery_level="new",
                    last_reviewed_at=None,
                    next_review_at=now,
                )
            )

        deck = FlashcardDeck(
            id=deck_id,
            title=f"Flashcards: {source_title[:40]}",
            source_title=source_title,
            source_type=source_type,  # type: ignore
            source_id=source_id,
            card_count=len(cards),
            cards=cards,
            created_at=now,
        )
        self.save_flashcard_deck(deck)
        return deck

    def _generate_fallback_flashcards(
        self, source_title: str, content_text: str, card_count: int
    ) -> List[Dict[str, str]]:
        sentences = [s.strip() for s in content_text.split(".") if len(s.strip().split()) >= 6]
        cards = []
        for idx in range(min(card_count, max(3, len(sentences)))):
            sentence = sentences[idx % len(sentences)] if sentences else f"Core principle of {source_title}"
            words = sentence.split()
            concept = " ".join(words[:3]) if len(words) >= 3 else "Academic Concept"
            cards.append({
                "front": f"Explain the significance of {concept} in {source_title}.",
                "back": sentence + ".",
                "category": "Foundations",
            })
        return cards

    def review_flashcard_spaced_repetition(
        self, card_id: str, rating: int
    ) -> Tuple[FlashcardItem, FlashcardDeck]:
        """
        Executes SuperMemo-inspired spaced repetition algorithm:
        rating 1 = Again / Hard: resets interval to 1 day, decreases ease factor.
        rating 2 = Good / Learning: normal interval progression.
        rating 3 = Easy / Mastered: accelerated interval progression, increases ease factor.
        """
        decks = self.list_flashcard_decks()
        target_card = None
        target_deck = None

        for d in decks:
            for c in d.cards:
                if c.id == card_id:
                    target_card = c
                    target_deck = d
                    break
            if target_card:
                break

        if not target_card or not target_deck:
            raise ValueError(f"Flashcard with ID {card_id} not found.")

        now = datetime.now(timezone.utc)
        target_card.last_reviewed_at = now

        if rating == 1:
            # Again / Hard
            target_card.repetition_count = 0
            target_card.interval_days = 1
            target_card.ease_factor = max(1.3, round(target_card.ease_factor - 0.2, 2))
            target_card.mastery_level = "learning"
            target_card.next_review_at = now + timedelta(days=1)
        elif rating == 2:
            # Good / Learning
            target_card.repetition_count += 1
            if target_card.interval_days == 0:
                target_card.interval_days = 1
            elif target_card.interval_days == 1:
                target_card.interval_days = 3
            else:
                target_card.interval_days = max(1, int(round(target_card.interval_days * target_card.ease_factor)))
            target_card.mastery_level = "mastered" if target_card.repetition_count >= 3 else "learning"
            target_card.next_review_at = now + timedelta(days=target_card.interval_days)
        elif rating == 3:
            # Easy / Mastered
            target_card.repetition_count += 1
            if target_card.interval_days == 0:
                target_card.interval_days = 3
            else:
                target_card.interval_days = max(3, int(round(target_card.interval_days * target_card.ease_factor * 1.3)))
            target_card.ease_factor = min(3.0, round(target_card.ease_factor + 0.15, 2))
            target_card.mastery_level = "mastered"
            target_card.next_review_at = now + timedelta(days=target_card.interval_days)

        self.save_flashcard_deck(target_deck)
        return target_card, target_deck

    def get_cards_due_for_review(self) -> List[FlashcardItem]:
        """Returns all flashcards currently due for spaced repetition review."""
        decks = self.list_flashcard_decks()
        now = datetime.now(timezone.utc)
        due_cards: List[FlashcardItem] = []

        for d in decks:
            for c in d.cards:
                if c.next_review_at <= now or c.mastery_level == "new":
                    due_cards.append(c)

        return due_cards

    def get_summary_metrics(self) -> SpacedRepetitionSummary:
        decks = self.list_flashcard_decks()
        now = datetime.now(timezone.utc)
        total_cards = 0
        due_count = 0
        new_count = 0
        learning_count = 0
        mastered_count = 0

        for d in decks:
            for c in d.cards:
                total_cards += 1
                if c.mastery_level == "new":
                    new_count += 1
                elif c.mastery_level == "learning":
                    learning_count += 1
                elif c.mastery_level == "mastered":
                    mastered_count += 1

                if c.next_review_at <= now or c.mastery_level == "new":
                    due_count += 1

        quizzes = self.list_quizzes()
        attempts = self.get_attempt_history()
        avg_score = (
            int(round(sum(a.score_percentage for a in attempts) / len(attempts)))
            if attempts
            else 0
        )

        return SpacedRepetitionSummary(
            total_cards=total_cards,
            due_today_count=due_count,
            new_count=new_count,
            learning_count=learning_count,
            mastered_count=mastered_count,
            total_quizzes=len(quizzes),
            total_attempts=len(attempts),
            average_quiz_score=avg_score,
            recent_attempts=attempts[:5],
        )


quiz_service = QuizService()
