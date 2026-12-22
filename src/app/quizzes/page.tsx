'use client';

import React, { useState, useEffect } from 'react';
import { AppShell } from '@/components/layout/AppShell';
import { PageHeader } from '@/components/common/PageHeader';
import {
  QuizItem,
  QuizAttemptResult,
  FlashcardDeck,
  FlashcardItem,
  SpacedRepetitionSummary,
} from '@/types';
import { cognifyApi, BackendDocumentListItem } from '@/lib/api';
import {
  HelpCircle,
  Sparkles,
  Layers,
  CheckCircle2,
  XCircle,
  RotateCw,
  ChevronLeft,
  ChevronRight,
  Award,
  BarChart3,
  RotateCcw,
  PlusCircle,
  ListOrdered,
  FileText,
  AlertCircle,
} from 'lucide-react';
import { Youtube } from '@/components/common/YoutubeIcon';

export default function QuizzesAndFlashcardsPage() {
  const [activeTab, setActiveTab] = useState<'quizzes' | 'flashcards' | 'revision'>('quizzes');

  // Quizzes State
  const [quizzes, setQuizzes] = useState<QuizItem[]>([]);
  const [selectedQuiz, setSelectedQuiz] = useState<QuizItem | null>(null);
  const [currentQuestionIdx, setCurrentQuestionIdx] = useState(0);
  const [selectedAnswers, setSelectedAnswers] = useState<Record<number, number>>({});
  const [quizAttemptResult, setQuizAttemptResult] = useState<QuizAttemptResult | null>(null);
  const [isSubmittingQuiz, setIsSubmittingQuiz] = useState(false);
  const [submitQuizError, setSubmitQuizError] = useState<string | null>(null);

  // Quiz Generation State
  const [availableDocs, setAvailableDocs] = useState<BackendDocumentListItem[]>([]);
  const [showGenModal, setShowGenModal] = useState(false);
  const [genSourceType, setGenSourceType] = useState<'pdf' | 'youtube'>('youtube');
  const [genDocId, setGenDocId] = useState('');
  const [genYoutubeUrl, setGenYoutubeUrl] = useState('');
  const [genQuestionCount, setGenQuestionCount] = useState(5);
  const [genDifficulty, setGenDifficulty] = useState<'Easy' | 'Medium' | 'Hard'>('Medium');
  const [isGeneratingQuiz, setIsGeneratingQuiz] = useState(false);
  const [genError, setGenError] = useState<string | null>(null);

  // Flashcards State
  const [decks, setDecks] = useState<FlashcardDeck[]>([]);
  const [selectedDeck, setSelectedDeck] = useState<FlashcardDeck | null>(null);
  const [cardIndex, setCardIndex] = useState(0);
  const [isFlipped, setIsFlipped] = useState(false);
  const [isReviewingCard, setIsReviewingCard] = useState(false);

  // Flashcards Generation State
  const [showDeckGenModal, setShowDeckGenModal] = useState(false);
  const [deckGenSourceType, setDeckGenSourceType] = useState<'pdf' | 'youtube'>('youtube');
  const [deckGenDocId, setDeckGenDocId] = useState('');
  const [deckGenYoutubeUrl, setDeckGenYoutubeUrl] = useState('');
  const [deckGenCardCount, setDeckGenCardCount] = useState(6);
  const [isGeneratingDeck, setIsGeneratingDeck] = useState(false);
  const [deckGenError, setDeckGenError] = useState<string | null>(null);

  // Spaced Repetition Summary
  const [summaryMetrics, setSummaryMetrics] = useState<SpacedRepetitionSummary | null>(null);

  // Load initial backend data
  useEffect(() => {
    let active = true;
    async function loadAllData() {
      try {
        const [quizzesData, decksData, metricsData, docsData] = await Promise.all([
          cognifyApi.getQuizzes(),
          cognifyApi.getFlashcardDecks(),
          cognifyApi.getRetentionSummary(),
          cognifyApi.listDocuments().catch(() => [] as BackendDocumentListItem[]),
        ]);

        if (!active) return;

        setAvailableDocs(docsData);
        if (docsData.length > 0) {
          setGenDocId((prev) => prev || docsData[0].id);
          setDeckGenDocId((prev) => prev || docsData[0].id);
        }

        if (quizzesData && quizzesData.length > 0) {
          setQuizzes(quizzesData);
          setSelectedQuiz((prev) => prev || quizzesData[0]);
        } else {
          setQuizzes([]);
          setSelectedQuiz(null);
        }

        if (decksData && decksData.length > 0) {
          setDecks(decksData);
          setSelectedDeck((prev) => prev || decksData[0]);
        } else {
          setDecks([]);
          setSelectedDeck(null);
        }

        if (metricsData) {
          setSummaryMetrics(metricsData);
        }
      } catch (err) {
        if (!active) return;
        console.error('Error loading quiz/flashcard data:', err);
        setQuizzes([]);
        setSelectedQuiz(null);
        setDecks([]);
        setSelectedDeck(null);
      }
    }
    void loadAllData();
    return () => {
      active = false;
    };
  }, []);

  // ---------------------------------------------------------------------------
  // Quiz Handlers
  // ---------------------------------------------------------------------------
  const handleSelectOption = (qIdx: number, optIdx: number) => {
    if (quizAttemptResult) return; // Prevent edits after submission
    setSelectedAnswers({
      ...selectedAnswers,
      [qIdx]: optIdx,
    });
  };

  const handleSubmitQuiz = async () => {
    if (!selectedQuiz) return;
    setIsSubmittingQuiz(true);
    setSubmitQuizError(null);
    try {
      const result = await cognifyApi.submitQuizAttempt(selectedQuiz.id, selectedAnswers);
      setQuizAttemptResult(result);
      // Reload summary metrics
      const updatedMetrics = await cognifyApi.getRetentionSummary();
      if (updatedMetrics) setSummaryMetrics(updatedMetrics);
    } catch (err: unknown) {
      setSubmitQuizError(err instanceof Error ? err.message : 'Failed to submit quiz attempt.');
    } finally {
      setIsSubmittingQuiz(false);
    }
  };

  const handleResetQuiz = () => {
    setCurrentQuestionIdx(0);
    setSelectedAnswers({});
    setQuizAttemptResult(null);
    setSubmitQuizError(null);
  };

  const handleGenerateNewQuiz = async (e: React.FormEvent) => {
    e.preventDefault();
    setGenError(null);
    setIsGeneratingQuiz(true);

    try {
      const newQuiz = await cognifyApi.generateQuiz({
        source_type: genSourceType,
        document_id: genSourceType === 'pdf' ? genDocId || undefined : undefined,
        video_url: genSourceType === 'youtube' ? genYoutubeUrl.trim() : undefined,
        question_count: genQuestionCount,
        difficulty: genDifficulty,
      });

      setQuizzes([newQuiz, ...quizzes]);
      setSelectedQuiz(newQuiz);
      handleResetQuiz();
      setShowGenModal(false);
    } catch (err: unknown) {
      setGenError(err instanceof Error ? err.message : 'Could not generate quiz from the selected source.');
    } finally {
      setIsGeneratingQuiz(false);
    }
  };

  const handleGenerateNewDeck = async (e: React.FormEvent) => {
    e.preventDefault();
    setDeckGenError(null);
    setIsGeneratingDeck(true);

    try {
      const newDeck = await cognifyApi.generateFlashcardDeck({
        source_type: deckGenSourceType,
        document_id: deckGenSourceType === 'pdf' ? deckGenDocId || undefined : undefined,
        video_url: deckGenSourceType === 'youtube' ? deckGenYoutubeUrl.trim() : undefined,
        card_count: deckGenCardCount,
      });

      setDecks([newDeck, ...decks]);
      setSelectedDeck(newDeck);
      setCardIndex(0);
      setIsFlipped(false);
      setShowDeckGenModal(false);

      // Refresh metrics
      const updatedMetrics = await cognifyApi.getRetentionSummary();
      if (updatedMetrics) setSummaryMetrics(updatedMetrics);
    } catch (err: unknown) {
      setDeckGenError(err instanceof Error ? err.message : 'Could not generate flashcard deck from the selected source.');
    } finally {
      setIsGeneratingDeck(false);
    }
  };

  // ---------------------------------------------------------------------------
  // Flashcard Handlers
  // ---------------------------------------------------------------------------
  const currentCard: FlashcardItem | undefined =
    selectedDeck && selectedDeck.cards.length > 0
      ? selectedDeck.cards[cardIndex]
      : undefined;

  const handleRateFlashcard = async (rating: number) => {
    if (!currentCard || !selectedDeck) return;
    setIsReviewingCard(true);

    try {
      const updatedCard = await cognifyApi.reviewFlashcard(currentCard.id, rating);

      // Update card in local deck state
      const updatedCards = [...selectedDeck.cards];
      updatedCards[cardIndex] = updatedCard;
      const updatedDeck = { ...selectedDeck, cards: updatedCards };
      setSelectedDeck(updatedDeck);

      // Advance to next card
      if (cardIndex < selectedDeck.cards.length - 1) {
        setCardIndex((prev) => prev + 1);
        setIsFlipped(false);
      }

      // Refresh metrics
      const updatedMetrics = await cognifyApi.getRetentionSummary();
      if (updatedMetrics) setSummaryMetrics(updatedMetrics);
    } catch (err) {
      console.error('Error submitting flashcard rating:', err);
    } finally {
      setIsReviewingCard(false);
    }
  };

  const handleStartDueQueue = async () => {
    try {
      const dueCards = await cognifyApi.getDueFlashcards();
      if (!dueCards || dueCards.length === 0) {
        alert('All caught up! No flashcards are currently due for spaced repetition review.');
        return;
      }
      const dueDeck: FlashcardDeck = {
        id: 'deck-due-queue',
        title: `⚡ Spaced Repetition Due Queue (${dueCards.length} cards)`,
        card_count: dueCards.length,
        cards: dueCards,
      };
      setSelectedDeck(dueDeck);
      setCardIndex(0);
      setIsFlipped(false);
      setActiveTab('flashcards');
    } catch (err) {
      console.error('Failed to load due cards:', err);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6 max-w-7xl mx-auto">
        <PageHeader
          title="Quizzes & flashcards"
          description="Generate multiple-choice practice tests and review spaced-repetition flashcards"
          actions={
            <div className="flex bg-neutral-100 p-1 rounded-lg border border-neutral-200/70">
              <button
                type="button"
                onClick={() => setActiveTab('quizzes')}
                className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors duration-150 flex items-center gap-1.5 focus-ring ${
                  activeTab === 'quizzes'
                    ? 'bg-white text-neutral-900 shadow-[0_1px_2px_rgba(0,0,0,0.05)]'
                    : 'text-neutral-600 hover:text-neutral-900'
                }`}
              >
                <HelpCircle className="w-3.5 h-3.5 text-blue-600" strokeWidth={1.5} />
                <span className="tabular-nums">Tests ({quizzes.length})</span>
              </button>

              <button
                type="button"
                onClick={() => setActiveTab('flashcards')}
                className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors duration-150 flex items-center gap-1.5 focus-ring ${
                  activeTab === 'flashcards'
                    ? 'bg-white text-neutral-900 shadow-[0_1px_2px_rgba(0,0,0,0.05)]'
                    : 'text-neutral-600 hover:text-neutral-900'
                }`}
              >
                <Layers className="w-3.5 h-3.5 text-neutral-600" strokeWidth={1.5} />
                <span className="tabular-nums">Flashcards ({decks.length})</span>
              </button>

              <button
                type="button"
                onClick={() => setActiveTab('revision')}
                className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors duration-150 flex items-center gap-1.5 focus-ring ${
                  activeTab === 'revision'
                    ? 'bg-white text-neutral-900 shadow-[0_1px_2px_rgba(0,0,0,0.05)]'
                    : 'text-neutral-600 hover:text-neutral-900'
                }`}
              >
                <BarChart3 className="w-3.5 h-3.5 text-neutral-600" strokeWidth={1.5} />
                <span>Retention</span>
              </button>
            </div>
          }
        />

        {/* ------------------------------------------------------------------- */}
        {/* TAB 1: PRACTICE QUIZZES                                             */}
        {/* ------------------------------------------------------------------- */}
        {activeTab === 'quizzes' && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            {/* Sidebar: Available Tests & Generator (4 cols) */}
            <div className="lg:col-span-4 space-y-4">
              {/* Generator Trigger Card */}
              <div className="bg-white rounded-xl border border-neutral-200/80 p-5 shadow-[0_1px_2px_rgba(0,0,0,0.03)] space-y-3">
                <div>
                  <h3 className="text-sm font-medium text-neutral-900">Generate new quiz</h3>
                  <p className="text-xs text-neutral-500 mt-1 leading-relaxed">
                    Synthesize 4-option multiple-choice questions from any uploaded PDF or YouTube lecture.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setShowGenModal(true)}
                  className="w-full py-2 px-3 bg-neutral-900 hover:bg-neutral-800 text-white font-medium text-xs rounded-lg transition-colors duration-150 flex items-center justify-center gap-1.5 focus-ring"
                >
                  <PlusCircle className="w-4 h-4" strokeWidth={1.5} />
                  <span>Configure &amp; generate</span>
                </button>
              </div>

              {/* Quiz Selection List */}
              <div className="bg-white rounded-xl border border-neutral-200 p-4 shadow-sm space-y-3">
                <h2 className="text-sm font-medium text-neutral-900 px-1">
                  Available Tests ({quizzes.length})
                </h2>
                <div className="space-y-2.5 max-h-[620px] overflow-y-auto pr-1">
                  {quizzes.map((quiz) => {
                    const isSelected = selectedQuiz?.id === quiz.id;
                    return (
                      <div
                        key={quiz.id}
                        onClick={() => {
                          setSelectedQuiz(quiz);
                          handleResetQuiz();
                        }}
                        className={`p-3.5 rounded-xl border cursor-pointer transition-colors ${
                          isSelected
                            ? 'bg-blue-50/60 border-blue-400 shadow-[0_1px_2px_rgba(0,0,0,0.03)] ring-1 ring-blue-300'
                            : 'bg-white border-neutral-200 hover:border-neutral-300'
                        }`}
                      >
                        <div className="flex items-center justify-between text-xs mb-1">
                          <span className="font-semibold text-neutral-900 line-clamp-1">
                            {quiz.title}
                          </span>
                        </div>
                        <p className="text-[11px] text-neutral-500 line-clamp-1 mb-2">
                          {quiz.source_title || quiz.documentTitle || 'Study Document'}
                        </p>
                        <div className="flex items-center justify-between text-[11px] text-neutral-600">
                          <span className="bg-neutral-100 px-2 py-0.5 rounded text-neutral-700 font-medium">
                            {quiz.questions.length} Questions • {quiz.difficulty}
                          </span>
                          {quiz.best_score !== undefined && quiz.best_score !== null ? (
                            <span className="font-semibold text-emerald-700 flex items-center gap-1">
                              <Award className="w-3 h-3 text-emerald-600" />
                              Best: {quiz.best_score}%
                            </span>
                          ) : (
                            <span className="text-neutral-400">Not Attempted</span>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>

            {/* Main Stage: Quiz Taking or Results Review (8 cols) */}
            <div className="lg:col-span-8">
              {!selectedQuiz ? (
                <div className="bg-white rounded-xl border border-neutral-200 p-12 text-center text-neutral-500">
                  Select a test from the left or generate a new one.
                </div>
              ) : quizAttemptResult ? (
                /* RESULTS & REVIEW SCREEN */
                <div className="bg-white rounded-xl border border-neutral-200 p-6 sm:p-8 shadow-sm space-y-6">
                  {/* Results Header */}
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-5 border-b border-neutral-100">
                    <div>
                      <div className="flex items-center gap-2 mb-1">
                        <span
                          className={`text-xs font-semibold px-2.5 py-0.5 rounded-full border ${
                            quizAttemptResult.passed
                              ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                              : 'bg-amber-50 text-amber-800 border-amber-200'
                          }`}
                        >
                          {quizAttemptResult.passed ? 'Passed Assessment' : 'Needs Review'}
                        </span>
                        <span className="text-xs text-neutral-400">
                          Completed {new Date(quizAttemptResult.completed_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                        </span>
                      </div>
                      <h2 className="text-xl font-medium text-neutral-900 tracking-tight">
                        Exam Results: {quizAttemptResult.quiz_title}
                      </h2>
                    </div>

                    <button
                      type="button"
                      onClick={handleResetQuiz}
                      className="inline-flex items-center gap-1.5 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold rounded-xl transition-colors shrink-0 shadow-[0_1px_2px_rgba(0,0,0,0.03)]"
                    >
                      <RotateCcw className="w-3.5 h-3.5" />
                      <span>Retake Quiz</span>
                    </button>
                  </div>

                  {/* Score Metrics Grid */}
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                    <div className="p-4 rounded-xl bg-neutral-50 border border-neutral-200 text-center">
                      <p className="text-xs text-neutral-500 font-medium">Final Score</p>
                      <p className="text-2xl font-medium text-neutral-900 mt-1">
                        {quizAttemptResult.score_percentage}%
                      </p>
                    </div>
                    <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-center">
                      <p className="text-xs text-emerald-700 font-medium">Correct Answers</p>
                      <p className="text-2xl font-medium text-emerald-800 mt-1">
                        {quizAttemptResult.correct_count} / {quizAttemptResult.total_questions}
                      </p>
                    </div>
                    <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-center">
                      <p className="text-xs text-rose-700 font-medium">Incorrect Answers</p>
                      <p className="text-2xl font-medium text-rose-800 mt-1">
                        {quizAttemptResult.total_questions - quizAttemptResult.correct_count}
                      </p>
                    </div>
                  </div>

                  {/* Question-by-Question Review Breakdown */}
                  <div className="space-y-4 pt-2">
                    <h3 className="text-sm font-medium text-neutral-900 flex items-center gap-2">
                      <ListOrdered className="w-4 h-4 text-blue-600" /> Detailed Question Analysis
                    </h3>

                    <div className="space-y-3.5">
                      {quizAttemptResult.review.map((item, idx) => (
                        <div
                          key={idx}
                          className={`p-4 rounded-xl border transition-colors space-y-3 ${
                            item.is_correct
                              ? 'bg-emerald-50/40 border-emerald-200'
                              : 'bg-rose-50/40 border-rose-200'
                          }`}
                        >
                          <div className="flex items-start justify-between gap-3">
                            <span className="text-xs font-medium text-neutral-900">
                              Question {idx + 1}: {item.question}
                            </span>
                            {item.is_correct ? (
                              <span className="text-xs font-semibold text-emerald-700 inline-flex items-center gap-1 shrink-0">
                                <CheckCircle2 className="w-4 h-4 text-emerald-600" /> Correct
                              </span>
                            ) : (
                              <span className="text-xs font-semibold text-rose-700 inline-flex items-center gap-1 shrink-0">
                                <XCircle className="w-4 h-4 text-rose-600" /> Incorrect
                              </span>
                            )}
                          </div>

                          {/* Options comparison */}
                          <div className="space-y-1.5 text-xs">
                            {item.options.map((opt, optIdx) => {
                              const isSelected = item.selected_option === optIdx;
                              const isCorrect = item.correct_option === optIdx;

                              let optStyle = 'bg-white border-neutral-200 text-neutral-700';
                              if (isCorrect) {
                                optStyle = 'bg-emerald-100/70 border-emerald-400 text-emerald-950 font-semibold';
                              } else if (isSelected && !isCorrect) {
                                optStyle = 'bg-rose-100/70 border-rose-400 text-rose-950';
                              }

                              return (
                                <div
                                  key={optIdx}
                                  className={`p-2.5 rounded-lg border flex items-center justify-between ${optStyle}`}
                                >
                                  <span>
                                    {String.fromCharCode(65 + optIdx)}. {opt}
                                  </span>
                                  {isCorrect && (
                                    <span className="text-[10px] text-emerald-800 font-medium uppercase">
                                      Correct Answer
                                    </span>
                                  )}
                                  {isSelected && !isCorrect && (
                                    <span className="text-[10px] text-rose-800 font-medium uppercase">
                                      Your Choice
                                    </span>
                                  )}
                                </div>
                              );
                            })}
                          </div>

                          {/* Explanation */}
                          <div className="pt-2 text-xs text-neutral-600 border-t border-neutral-200/60 leading-relaxed">
                            <span className="font-semibold text-neutral-800">Concept Explanation: </span>
                            {item.explanation}
                            {item.citation && (
                              <span className="font-mono text-blue-600 ml-1.5">[{item.citation}]</span>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              ) : (
                /* ACTIVE QUIZ TAKING SCREEN */
                <div className="bg-white rounded-xl border border-neutral-200 p-6 sm:p-8 shadow-sm space-y-6">
                  {/* Question Progress Header */}
                  <div className="space-y-3 pb-4 border-b border-neutral-100">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-blue-700 bg-blue-50 px-2.5 py-1 rounded-md border border-blue-200/60">
                        {selectedQuiz.difficulty} Assessment • {selectedQuiz.source_title}
                      </span>
                      <span className="text-xs font-medium text-neutral-700">
                        Question {currentQuestionIdx + 1} of {selectedQuiz.questions.length}
                      </span>
                    </div>

                    <h2 className="text-lg sm:text-xl font-medium text-neutral-900 tracking-tight">
                      {selectedQuiz.title}
                    </h2>

                    {/* Progress Bar */}
                    <div className="w-full bg-neutral-100 h-2 rounded-full overflow-hidden">
                      <div
                        className="bg-blue-600 h-full rounded-full transition-colors duration-300"
                        style={{
                          width: `${((currentQuestionIdx + 1) / selectedQuiz.questions.length) * 100}%`,
                        }}
                      />
                    </div>
                  </div>

                  {/* Active Question Prompt */}
                  {selectedQuiz.questions[currentQuestionIdx] && (
                    <div className="space-y-5">
                      <p className="text-base sm:text-lg font-semibold text-neutral-900 leading-relaxed">
                        {selectedQuiz.questions[currentQuestionIdx].question}
                      </p>

                      {/* 4 Options */}
                      <div className="space-y-3">
                        {selectedQuiz.questions[currentQuestionIdx].options.map((opt, optIdx) => {
                          const isSelected = selectedAnswers[currentQuestionIdx] === optIdx;

                          return (
                            <div
                              key={optIdx}
                              onClick={() => handleSelectOption(currentQuestionIdx, optIdx)}
                              className={`p-4 rounded-xl border cursor-pointer transition-colors flex items-start gap-3.5 ${
                                isSelected
                                  ? 'bg-blue-50/80 border-blue-500 shadow-[0_1px_2px_rgba(0,0,0,0.03)] text-blue-950 font-medium ring-1 ring-blue-400'
                                  : 'bg-neutral-50 border-neutral-200 hover:bg-neutral-100/70 text-neutral-800'
                              }`}
                            >
                              <span
                                className={`w-6 h-6 rounded-full border text-xs font-medium flex items-center justify-center shrink-0 mt-0.5 ${
                                  isSelected
                                    ? 'bg-blue-600 text-white border-blue-600'
                                    : 'border-neutral-300 text-neutral-600 bg-white'
                                }`}
                              >
                                {String.fromCharCode(65 + optIdx)}
                              </span>
                              <span className="text-sm leading-relaxed">{opt}</span>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}

                  {submitQuizError && (
                    <div className="p-3 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-700 flex items-center gap-2">
                      <AlertCircle className="w-4 h-4 text-rose-500 shrink-0" />
                      <span>{submitQuizError}</span>
                    </div>
                  )}

                  {/* Navigation & Submit Controls */}
                  <div className="flex items-center justify-between pt-5 border-t border-neutral-100">
                    <button
                      type="button"
                      disabled={currentQuestionIdx === 0}
                      onClick={() => setCurrentQuestionIdx((prev) => Math.max(0, prev - 1))}
                      className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-neutral-700 bg-neutral-100 hover:bg-neutral-200 disabled:opacity-40 rounded-xl transition-colors"
                    >
                      <ChevronLeft className="w-4 h-4" />
                      <span>Previous</span>
                    </button>

                    <div className="flex items-center gap-2">
                      {currentQuestionIdx < selectedQuiz.questions.length - 1 ? (
                        <button
                          type="button"
                          onClick={() => setCurrentQuestionIdx((prev) => prev + 1)}
                          className="inline-flex items-center gap-1.5 px-5 py-2 text-xs font-semibold text-white bg-blue-600 hover:bg-blue-700 rounded-xl transition-colors shadow-[0_1px_2px_rgba(0,0,0,0.03)]"
                        >
                          <span>Next</span>
                          <ChevronRight className="w-4 h-4" />
                        </button>
                      ) : (
                        <button
                          type="button"
                          disabled={isSubmittingQuiz}
                          onClick={handleSubmitQuiz}
                          className="inline-flex items-center gap-1.5 px-6 py-2.5 text-xs font-medium text-white bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 rounded-xl transition-colors shadow-xs"
                        >
                          {isSubmittingQuiz ? (
                            <>
                              <Sparkles className="w-4 h-4 animate-spin" />
                              <span>Evaluating Answers...</span>
                            </>
                          ) : (
                            <>
                              <CheckCircle2 className="w-4 h-4" />
                              <span>Submit & Score Exam</span>
                            </>
                          )}
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        )}

        {/* ------------------------------------------------------------------- */}
        {/* TAB 2: INTERACTIVE FLASHCARDS                                       */}
        {/* ------------------------------------------------------------------- */}
        {activeTab === 'flashcards' && (
          <div className="max-w-3xl mx-auto space-y-6">
            {/* Deck Selector & Controls */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-white p-4 rounded-xl border border-neutral-200 shadow-sm">
              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold text-neutral-500">Active Deck:</span>
                <select
                  value={selectedDeck?.id}
                  onChange={(e) => {
                    const found = decks.find((d) => d.id === e.target.value);
                    if (found) {
                      setSelectedDeck(found);
                      setCardIndex(0);
                      setIsFlipped(false);
                    }
                  }}
                  className="text-xs font-semibold bg-neutral-50 border border-neutral-200 rounded-lg p-2 text-neutral-800"
                >
                  {decks.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.title} ({d.cards.length} cards)
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setShowDeckGenModal(true)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold rounded-lg shadow-[0_1px_2px_rgba(0,0,0,0.03)] transition-colors"
                >
                  <PlusCircle className="w-3.5 h-3.5" />
                  <span>Generate Flashcards</span>
                </button>

                <button
                  type="button"
                  onClick={handleStartDueQueue}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 text-xs font-semibold rounded-lg border border-indigo-200 transition-colors"
                >
                  <span>⚡ Review Due Cards Today</span>
                </button>
              </div>
            </div>

            {/* Flashcard Viewer */}
            {!currentCard ? (
              <div className="bg-white rounded-xl border border-neutral-200 p-12 text-center text-neutral-500 space-y-3">
                <p>No cards in this deck.</p>
                <button
                  type="button"
                  onClick={() => setShowDeckGenModal(true)}
                  className="inline-flex items-center gap-1.5 px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold rounded-xl shadow-xs transition-colors"
                >
                  <PlusCircle className="w-4 h-4" />
                  <span>Generate New Deck</span>
                </button>
              </div>
            ) : (
              <div className="space-y-4">
                <div className="flex items-center justify-between text-xs text-neutral-500 px-1">
                  <span className="font-semibold text-neutral-700">
                    Card {cardIndex + 1} of {selectedDeck?.cards.length}
                  </span>
                  <div className="flex items-center gap-2">
                    <span
                      className={`px-2 py-0.5 rounded-full font-medium uppercase text-[10px] ${
                        currentCard.mastery_level === 'mastered'
                          ? 'bg-emerald-100 text-emerald-800'
                          : currentCard.mastery_level === 'learning'
                          ? 'bg-amber-100 text-amber-800'
                          : 'bg-blue-100 text-blue-800'
                      }`}
                    >
                      {currentCard.mastery_level || 'New'}
                    </span>
                    <span className="text-neutral-400">
                      Interval: {currentCard.interval_days || 0}d
                    </span>
                  </div>
                </div>

                {/* 3D Flip Card Container */}
                <div
                  onClick={() => setIsFlipped(!isFlipped)}
                  className="bg-white rounded-xl border-2 border-neutral-200 hover:border-blue-400 shadow-md p-8 sm:p-14 min-h-[300px] flex flex-col justify-between cursor-pointer transition-colors select-none text-center relative"
                >
                  <div className="flex justify-between items-center text-xs text-neutral-400">
                    <span className="font-semibold text-blue-600 bg-blue-50 px-2 py-0.5 rounded">
                      {currentCard.category}
                    </span>
                    <span className="text-[11px] bg-neutral-100 px-2.5 py-1 rounded-md font-medium text-neutral-600">
                      {isFlipped ? 'Answer (Reverse)' : 'Prompt (Front)'}
                    </span>
                  </div>

                  <div className="py-8">
                    <p className="text-lg sm:text-2xl font-medium text-neutral-900 leading-relaxed whitespace-pre-wrap">
                      {isFlipped ? currentCard.back : currentCard.front}
                    </p>
                  </div>

                  <div className="text-xs text-neutral-400 flex items-center justify-center gap-1.5">
                    <RotateCw className="w-3.5 h-3.5" />
                    <span>Click card to reveal {isFlipped ? 'prompt' : 'answer'}</span>
                  </div>
                </div>

                {/* SM-2 Spaced Repetition Rating Buttons */}
                {isFlipped && (
                  <div className="p-4 bg-neutral-50 border border-neutral-200 rounded-xl space-y-2">
                    <p className="text-xs font-semibold text-neutral-700 text-center">
                      Rate your recall accuracy to schedule the next review:
                    </p>
                    <div className="grid grid-cols-3 gap-3">
                      <button
                        type="button"
                        disabled={isReviewingCard}
                        onClick={() => handleRateFlashcard(1)}
                        className="py-2.5 px-3 bg-rose-50 hover:bg-rose-100 text-rose-800 font-semibold text-xs rounded-xl border border-rose-200 transition-colors"
                      >
                        <div>Again / Hard</div>
                        <div className="text-[10px] text-rose-600 font-normal mt-0.5">Repeat in 1 day</div>
                      </button>

                      <button
                        type="button"
                        disabled={isReviewingCard}
                        onClick={() => handleRateFlashcard(2)}
                        className="py-2.5 px-3 bg-amber-50 hover:bg-amber-100 text-amber-800 font-semibold text-xs rounded-xl border border-amber-200 transition-colors"
                      >
                        <div>Good / Recalled</div>
                        <div className="text-[10px] text-amber-600 font-normal mt-0.5">Repeat in 3 days</div>
                      </button>

                      <button
                        type="button"
                        disabled={isReviewingCard}
                        onClick={() => handleRateFlashcard(3)}
                        className="py-2.5 px-3 bg-emerald-50 hover:bg-emerald-100 text-emerald-800 font-semibold text-xs rounded-xl border border-emerald-200 transition-colors"
                      >
                        <div>Easy / Mastered</div>
                        <div className="text-[10px] text-emerald-600 font-normal mt-0.5">Repeat in 7+ days</div>
                      </button>
                    </div>
                  </div>
                )}

                {/* Card Navigation Controls */}
                <div className="flex items-center justify-between gap-4 pt-2">
                  <button
                    type="button"
                    disabled={cardIndex === 0}
                    onClick={() => {
                      setCardIndex((prev) => Math.max(0, prev - 1));
                      setIsFlipped(false);
                    }}
                    className="inline-flex items-center gap-1 px-4 py-2 bg-white border border-neutral-200 hover:bg-neutral-50 disabled:opacity-40 rounded-xl text-xs font-semibold text-neutral-700"
                  >
                    <ChevronLeft className="w-4 h-4" />
                    <span>Previous</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setIsFlipped(!isFlipped)}
                    className="inline-flex items-center gap-1.5 px-4 py-2 bg-neutral-100 hover:bg-neutral-200 text-neutral-700 text-xs font-semibold rounded-xl"
                  >
                    <RotateCw className="w-3.5 h-3.5" />
                    <span>Flip</span>
                  </button>

                  <button
                    type="button"
                    disabled={!selectedDeck || cardIndex === selectedDeck.cards.length - 1}
                    onClick={() => {
                      setCardIndex((prev) => Math.min(selectedDeck!.cards.length - 1, prev + 1));
                      setIsFlipped(false);
                    }}
                    className="inline-flex items-center gap-1 px-4 py-2 bg-white border border-neutral-200 hover:bg-neutral-50 disabled:opacity-40 rounded-xl text-xs font-semibold text-neutral-700"
                  >
                    <span>Next</span>
                    <ChevronRight className="w-4 h-4" />
                  </button>
                </div>
              </div>
            )}
          </div>
        )}

        {/* ------------------------------------------------------------------- */}
        {/* TAB 3: SPACED REPETITION DASHBOARD                                  */}
        {/* ------------------------------------------------------------------- */}
        {activeTab === 'revision' && (
          <div className="space-y-6">
            {/* Metric Cards */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="bg-white rounded-xl border border-neutral-200 p-5 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
                <span className="text-xs font-semibold text-indigo-600 bg-indigo-50 px-2.5 py-0.5 rounded-md">
                  Due Today
                </span>
                <p className="text-3xl font-medium text-neutral-900 mt-2">
                  {summaryMetrics?.due_today_count || 0}
                </p>
                <p className="text-xs text-neutral-500 mt-1">Cards scheduled for review</p>
              </div>

              <div className="bg-white rounded-xl border border-neutral-200 p-5 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
                <span className="text-xs font-semibold text-emerald-600 bg-emerald-50 px-2.5 py-0.5 rounded-md">
                  Mastered Cards
                </span>
                <p className="text-3xl font-medium text-emerald-700 mt-2">
                  {summaryMetrics?.mastered_count || 0}
                </p>
                <p className="text-xs text-neutral-500 mt-1">Long-term memory consolidated</p>
              </div>

              <div className="bg-white rounded-xl border border-neutral-200 p-5 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
                <span className="text-xs font-semibold text-blue-600 bg-blue-50 px-2.5 py-0.5 rounded-md">
                  Total Cards In Library
                </span>
                <p className="text-3xl font-medium text-neutral-900 mt-2">
                  {summaryMetrics?.total_cards || 0}
                </p>
                <p className="text-xs text-neutral-500 mt-1">Across all decks and lectures</p>
              </div>

              <div className="bg-white rounded-xl border border-neutral-200 p-5 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
                <span className="text-xs font-semibold text-amber-600 bg-amber-50 px-2.5 py-0.5 rounded-md">
                  Average Quiz Score
                </span>
                <p className="text-3xl font-medium text-neutral-900 mt-2">
                  {summaryMetrics?.average_quiz_score || 0}%
                </p>
                <p className="text-xs text-neutral-500 mt-1">Across {summaryMetrics?.total_attempts || 0} attempts</p>
              </div>
            </div>

            {/* Quick Action Queue Card */}
            <div className="bg-white rounded-xl border border-neutral-200/80 p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
              <div>
                <h3 className="text-base font-medium text-neutral-900">Active recall review queue</h3>
                <p className="text-xs text-neutral-600 mt-1 tabular-nums">
                  {summaryMetrics?.due_today_count || 0} cards due for SM-2 spaced repetition review.
                </p>
              </div>
              <button
                type="button"
                onClick={handleStartDueQueue}
                className="px-4 py-2 bg-neutral-900 text-white font-medium text-xs rounded-lg hover:bg-neutral-800 transition-colors duration-150 shrink-0 focus-ring"
              >
                Launch review queue
              </button>
            </div>

            {/* Attempt History */}
            <div className="bg-white rounded-xl border border-neutral-200 p-6 shadow-sm space-y-4">
              <h3 className="text-base font-medium text-neutral-900">
                Recent Test Attempts History
              </h3>

              {!summaryMetrics?.recent_attempts || summaryMetrics.recent_attempts.length === 0 ? (
                <div className="p-8 text-center text-xs text-neutral-400 bg-neutral-50 rounded-xl">
                  No exam attempts recorded yet. Take your first practice test to track your performance!
                </div>
              ) : (
                <div className="space-y-3">
                  {summaryMetrics.recent_attempts.map((att) => (
                    <div
                      key={att.attempt_id}
                      className="p-4 rounded-xl border border-neutral-200 flex items-center justify-between gap-4 bg-neutral-50/50"
                    >
                      <div className="space-y-1">
                        <p className="text-sm font-semibold text-neutral-900">{att.quiz_title}</p>
                        <p className="text-xs text-neutral-500">
                          {att.source_title} • Completed{' '}
                          {new Date(att.completed_at).toLocaleDateString()}
                        </p>
                      </div>

                      <div className="text-right">
                        <span
                          className={`text-sm font-medium px-2.5 py-1 rounded-lg ${
                            att.passed
                              ? 'bg-emerald-100 text-emerald-800'
                              : 'bg-amber-100 text-amber-800'
                          }`}
                        >
                          {att.score_percentage}%
                        </span>
                        <p className="text-[11px] text-neutral-400 mt-1">
                          {att.correct_count} of {att.total_questions} correct
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* ------------------------------------------------------------------- */}
        {/* QUIZ GENERATION MODAL                                               */}
        {/* ------------------------------------------------------------------- */}
        {showGenModal && (
          <div className="fixed inset-0 z-50 bg-neutral-900/40 backdrop-blur-xs flex items-center justify-center p-4">
            <div className="bg-white rounded-xl border border-neutral-200 max-w-lg w-full p-6 shadow-xl space-y-5">
              <div className="flex items-center justify-between pb-3 border-b border-neutral-100">
                <h3 className="text-base font-medium text-neutral-900">
                  Configure Practice Test Generation
                </h3>
                <button
                  type="button"
                  onClick={() => setShowGenModal(false)}
                  className="text-neutral-400 hover:text-neutral-600 text-sm font-medium"
                >
                  ✕
                </button>
              </div>

              <form onSubmit={handleGenerateNewQuiz} className="space-y-4">
                {/* Source Selection */}
                <div>
                  <label className="text-xs font-semibold text-neutral-700 block mb-1.5">
                    Source Material Medium:
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <button
                      type="button"
                      onClick={() => setGenSourceType('youtube')}
                      className={`p-2.5 rounded-xl border text-xs font-semibold flex items-center justify-center gap-1.5 transition-colors ${
                        genSourceType === 'youtube'
                          ? 'bg-red-50 border-red-300 text-red-700 ring-1 ring-red-300'
                          : 'bg-neutral-50 border-neutral-200 text-neutral-600'
                      }`}
                    >
                      <Youtube className="w-4 h-4 text-red-500" />
                      <span>YouTube Lecture</span>
                    </button>

                    <button
                      type="button"
                      onClick={() => setGenSourceType('pdf')}
                      className={`p-2.5 rounded-xl border text-xs font-semibold flex items-center justify-center gap-1.5 transition-colors ${
                        genSourceType === 'pdf'
                          ? 'bg-blue-50 border-blue-300 text-blue-700 ring-1 ring-blue-300'
                          : 'bg-neutral-50 border-neutral-200 text-neutral-600'
                      }`}
                    >
                      <FileText className="w-4 h-4 text-blue-600" />
                      <span>PDF Document</span>
                    </button>
                  </div>
                </div>

                {/* YouTube URL or PDF Dropdown */}
                {genSourceType === 'youtube' ? (
                  <div>
                    <label className="text-xs font-semibold text-neutral-700 block mb-1">
                      YouTube Lecture URL:
                    </label>
                    <input
                      type="text"
                      value={genYoutubeUrl}
                      onChange={(e) => setGenYoutubeUrl(e.target.value)}
                      placeholder="https://www.youtube.com/watch?v=..."
                      className="w-full text-xs bg-neutral-50 border border-neutral-200 rounded-xl p-2.5 text-neutral-900 focus:outline-none focus:ring-1 focus:ring-blue-500"
                    />
                  </div>
                ) : (
                  <div>
                    <label className="text-xs font-semibold text-neutral-700 block mb-1">
                      Select PDF Document:
                    </label>
                    <select
                      value={genDocId}
                      onChange={(e) => setGenDocId(e.target.value)}
                      className="w-full text-xs bg-neutral-50 border border-neutral-200 rounded-xl p-2.5 text-neutral-900"
                    >
                      <option value="">Choose from library...</option>
                      {availableDocs.map((d) => (
                        <option key={d.id} value={d.id}>
                          {d.original_filename}
                        </option>
                      ))}
                    </select>
                  </div>
                )}

                {/* Question Count & Difficulty */}
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="text-xs font-semibold text-neutral-700 block mb-1">
                      Question Count:
                    </label>
                    <select
                      value={genQuestionCount}
                      onChange={(e) => setGenQuestionCount(parseInt(e.target.value, 10))}
                      className="w-full text-xs bg-neutral-50 border border-neutral-200 rounded-xl p-2.5 text-neutral-900"
                    >
                      <option value={5}>5 Questions (Quick Check)</option>
                      <option value={10}>10 Questions (Standard)</option>
                      <option value={15}>15 Questions (Comprehensive)</option>
                    </select>
                  </div>

                  <div>
                    <label className="text-xs font-semibold text-neutral-700 block mb-1">
                      Difficulty Level:
                    </label>
                    <select
                      value={genDifficulty}
                      onChange={(e) => setGenDifficulty(e.target.value as 'Easy' | 'Medium' | 'Hard')}
                      className="w-full text-xs bg-neutral-50 border border-neutral-200 rounded-xl p-2.5 text-neutral-900"
                    >
                      <option value="Easy">Easy (Foundational)</option>
                      <option value="Medium">Medium (Application)</option>
                      <option value="Hard">Hard (Analytical)</option>
                    </select>
                  </div>
                </div>

                {genError && (
                  <div className="p-3 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-700 flex items-center gap-2">
                    <AlertCircle className="w-4 h-4 text-rose-500 shrink-0" />
                    <span>{genError}</span>
                  </div>
                )}

                <div className="pt-2 flex items-center justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => setShowGenModal(false)}
                    className="px-4 py-2 text-xs font-semibold text-neutral-600 hover:text-neutral-900"
                  >
                    Cancel
                  </button>

                  <button
                    type="submit"
                    disabled={isGeneratingQuiz}
                    className="px-5 py-2.5 bg-blue-600 hover:bg-blue-700 disabled:bg-blue-400 text-white font-semibold text-xs rounded-xl shadow-xs transition-colors flex items-center gap-1.5"
                  >
                    {isGeneratingQuiz ? (
                      <>
                        <Sparkles className="w-4 h-4 animate-spin" />
                        <span>Synthesizing Exam...</span>
                      </>
                    ) : (
                      <>
                        <Sparkles className="w-4 h-4" />
                        <span>Generate Exam</span>
                      </>
                    )}
                  </button>
                </div>
              </form>
            </div>
          </div>
        )}

        {/* ------------------------------------------------------------------- */}
        {/* FLASHCARD DECK GENERATION MODAL                                     */}
        {/* ------------------------------------------------------------------- */}
        {showDeckGenModal && (
          <div className="fixed inset-0 z-50 bg-neutral-900/40 backdrop-blur-xs flex items-center justify-center p-4">
            <div className="bg-white rounded-xl border border-neutral-200 max-w-lg w-full p-6 shadow-xl space-y-5">
              <div className="flex items-center justify-between pb-3 border-b border-neutral-100">
                <h3 className="text-base font-medium text-neutral-900">
                  Generate Spaced Repetition Flashcards
                </h3>
                <button
                  type="button"
                  onClick={() => setShowDeckGenModal(false)}
                  className="text-neutral-400 hover:text-neutral-600 text-sm font-medium"
                >
                  ✕
                </button>
              </div>

              <form onSubmit={handleGenerateNewDeck} className="space-y-4">
                {/* Source Selection */}
                <div>
                  <label className="text-xs font-semibold text-neutral-700 block mb-1.5">
                    Source Material Medium:
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <button
                      type="button"
                      onClick={() => setDeckGenSourceType('youtube')}
                      className={`p-2.5 rounded-xl border text-xs font-semibold flex items-center justify-center gap-1.5 transition-colors ${
                        deckGenSourceType === 'youtube'
                          ? 'bg-red-50 border-red-300 text-red-700 ring-1 ring-red-300'
                          : 'bg-neutral-50 border-neutral-200 text-neutral-600'
                      }`}
                    >
                      <Youtube className="w-4 h-4 text-red-500" />
                      <span>YouTube Lecture</span>
                    </button>

                    <button
                      type="button"
                      onClick={() => setDeckGenSourceType('pdf')}
                      className={`p-2.5 rounded-xl border text-xs font-semibold flex items-center justify-center gap-1.5 transition-colors ${
                        deckGenSourceType === 'pdf'
                          ? 'bg-blue-50 border-blue-300 text-blue-700 ring-1 ring-blue-300'
                          : 'bg-neutral-50 border-neutral-200 text-neutral-600'
                      }`}
                    >
                      <FileText className="w-4 h-4 text-blue-600" />
                      <span>PDF Document</span>
                    </button>
                  </div>
                </div>

                {/* YouTube URL or PDF Dropdown */}
                {deckGenSourceType === 'youtube' ? (
                  <div>
                    <label className="text-xs font-semibold text-neutral-700 block mb-1">
                      YouTube Lecture URL:
                    </label>
                    <input
                      type="text"
                      value={deckGenYoutubeUrl}
                      onChange={(e) => setDeckGenYoutubeUrl(e.target.value)}
                      placeholder="https://www.youtube.com/watch?v=..."
                      className="w-full text-xs bg-neutral-50 border border-neutral-200 rounded-xl p-2.5 text-neutral-900 focus:outline-none focus:ring-1 focus:ring-blue-500"
                    />
                  </div>
                ) : (
                  <div>
                    <label className="text-xs font-semibold text-neutral-700 block mb-1">
                      Select PDF Document:
                    </label>
                    <select
                      value={deckGenDocId}
                      onChange={(e) => setDeckGenDocId(e.target.value)}
                      className="w-full text-xs bg-neutral-50 border border-neutral-200 rounded-xl p-2.5 text-neutral-900"
                    >
                      <option value="">Choose from library...</option>
                      {availableDocs.map((d) => (
                        <option key={d.id} value={d.id}>
                          {d.original_filename}
                        </option>
                      ))}
                    </select>
                  </div>
                )}

                {/* Card Count */}
                <div>
                  <label className="text-xs font-semibold text-neutral-700 block mb-1">
                    Card Count:
                  </label>
                  <select
                    value={deckGenCardCount}
                    onChange={(e) => setDeckGenCardCount(parseInt(e.target.value, 10))}
                    className="w-full text-xs bg-neutral-50 border border-neutral-200 rounded-xl p-2.5 text-neutral-900"
                  >
                    <option value={4}>4 Cards (Quick Review)</option>
                    <option value={6}>6 Cards (Standard Deck)</option>
                    <option value={10}>10 Cards (Deep Recall)</option>
                  </select>
                </div>

                {deckGenError && (
                  <div className="p-3 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-700 flex items-center gap-2">
                    <AlertCircle className="w-4 h-4 text-rose-500 shrink-0" />
                    <span>{deckGenError}</span>
                  </div>
                )}

                <div className="pt-2 flex items-center justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => setShowDeckGenModal(false)}
                    className="px-4 py-2 text-xs font-semibold text-neutral-600 hover:text-neutral-900"
                  >
                    Cancel
                  </button>

                  <button
                    type="submit"
                    disabled={isGeneratingDeck}
                    className="px-5 py-2.5 bg-emerald-600 hover:bg-emerald-700 disabled:bg-emerald-400 text-white font-semibold text-xs rounded-xl shadow-xs transition-colors flex items-center gap-1.5"
                  >
                    {isGeneratingDeck ? (
                      <>
                        <Sparkles className="w-4 h-4 animate-spin" />
                        <span>Synthesizing Cards...</span>
                      </>
                    ) : (
                      <>
                        <Layers className="w-4 h-4" />
                        <span>Generate Flashcards</span>
                      </>
                    )}
                  </button>
                </div>
              </form>
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
