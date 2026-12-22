'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { AppShell } from '@/components/layout/AppShell';
import { PageHeader } from '@/components/common/PageHeader';
import { Card } from '@/components/common/Card';
import { Button } from '@/components/common/Button';
import { EmptyState } from '@/components/common/EmptyState';
import { useAuth } from '@/context/AuthContext';
import { cognifyApi } from '@/lib/api';
import type { FlashcardItem, QuizItem, SpacedRepetitionSummary } from '@/types';
import { TrendingUp, Layers, HelpCircle, Loader2, ArrowRight } from 'lucide-react';

export default function ProgressAndRevisionPage() {
  const router = useRouter();
  const { isAuthenticated } = useAuth();
  const [loading, setLoading] = useState(true);
  const [metrics, setMetrics] = useState<SpacedRepetitionSummary | null>(null);
  const [dueCards, setDueCards] = useState<FlashcardItem[]>([]);
  const [quizzes, setQuizzes] = useState<QuizItem[]>([]);

  useEffect(() => {
    let active = true;
    Promise.all([
      cognifyApi.getRetentionSummary().catch(() => null),
      cognifyApi.getDueFlashcards().catch(() => [] as FlashcardItem[]),
      cognifyApi.getQuizzes().catch(() => [] as QuizItem[]),
    ])
      .then(([ret, due, qzs]) => {
        if (!active) return;
        setMetrics(ret);
        setDueCards(due);
        setQuizzes(qzs);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [isAuthenticated]);

  const hasActivity =
    (metrics?.total_attempts ?? 0) > 0 ||
    (metrics?.mastered_count ?? 0) > 0 ||
    quizzes.length > 0 ||
    dueCards.length > 0;

  const statItems = [
    {
      label: 'Average quiz accuracy',
      value: metrics ? `${Math.round(metrics.average_quiz_score)}%` : '0%',
      meta: `${metrics?.total_attempts ?? 0} completed attempts`,
    },
    {
      label: 'Cards mastered',
      value: metrics?.mastered_count ?? 0,
      meta: `${metrics?.total_cards ?? 0} total flashcards`,
    },
    {
      label: 'Due for review',
      value: dueCards.length,
      meta: 'Scheduled by SM-2',
      accent: dueCards.length > 0,
    },
    {
      label: 'Generated quizzes',
      value: quizzes.length,
      meta: 'Active recall sets',
    },
  ];

  return (
    <AppShell>
      <div className="space-y-8">
        <PageHeader
          title="Progress & revision"
          description="Track quiz accuracy, mastered flashcards, and scheduled spaced repetition reviews"
          actions={
            <Button
              variant="primary"
              size="sm"
              onClick={() => router.push('/quizzes')}
              leftIcon={<HelpCircle className="w-4 h-4" strokeWidth={1.5} />}
              className="bg-neutral-900 hover:bg-neutral-800 text-white"
            >
              Practice now
            </Button>
          }
        />

        {loading ? (
          <Card className="flex items-center justify-center py-12">
            <div className="flex items-center gap-2.5 text-sm text-neutral-500">
              <Loader2 className="w-4 h-4 animate-spin text-blue-600" strokeWidth={1.5} />
              <span>Loading progress metrics</span>
            </div>
          </Card>
        ) : !hasActivity ? (
          <EmptyState
            icon={TrendingUp}
            title="No study progress recorded yet"
            description="Complete a practice quiz or review flashcards to see your accuracy, mastered cards, and revision queue."
            actionLabel="Go to quizzes & flashcards"
            onAction={() => router.push('/quizzes')}
          />
        ) : (
          <>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              {statItems.map((item) => (
                <Card key={item.label} padding="md">
                  <p className="text-xs font-normal text-neutral-500">{item.label}</p>
                  <p
                    className={`text-[28px] leading-none font-medium tabular-nums mt-2.5 ${
                      item.accent ? 'text-blue-600' : 'text-neutral-900'
                    }`}
                  >
                    {item.value}
                  </p>
                  <p className="text-xs font-mono text-neutral-500 mt-2.5 tabular-nums">
                    {item.meta}
                  </p>
                </Card>
              ))}
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              <Card className="lg:col-span-8" padding="none">
                <div className="px-6 py-4 border-b border-neutral-200/70 flex items-center justify-between">
                  <h2 className="text-sm font-medium text-neutral-900">Quiz history</h2>
                  <Link
                    href="/quizzes"
                    className="text-xs font-medium text-blue-600 hover:text-blue-700 transition-colors duration-150 focus-ring rounded"
                  >
                    Open quizzes
                  </Link>
                </div>

                {quizzes.length === 0 ? (
                  <div className="p-6 text-sm text-neutral-500">
                    No quizzes created yet. Generate a quiz from any PDF or YouTube lecture.
                  </div>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-neutral-50 text-neutral-600 border-b border-neutral-200/80">
                        <tr>
                          <th className="py-2.5 px-6 font-medium">Quiz title</th>
                          <th className="py-2.5 px-4 font-medium">Source</th>
                          <th className="py-2.5 px-4 font-medium">Difficulty</th>
                          <th className="py-2.5 px-6 font-medium text-right">Best score</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-neutral-100 text-neutral-800">
                        {quizzes.map((q) => (
                          <tr key={q.id} className="hover:bg-neutral-50/70 transition-colors duration-150">
                            <td className="py-3 px-6 font-medium text-neutral-900">{q.title}</td>
                            <td className="py-3 px-4 text-neutral-500">{q.documentTitle}</td>
                            <td className="py-3 px-4">
                              <span className="bg-neutral-100 text-neutral-700 px-2 py-0.5 rounded font-medium">
                                {q.difficulty}
                              </span>
                            </td>
                            <td className="py-3 px-6 font-mono font-medium text-right tabular-nums text-neutral-900">
                              {q.bestScore !== undefined && q.bestScore !== null ? `${q.bestScore}%` : '—'}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </Card>

              <Card className="lg:col-span-4" padding="none">
                <div className="px-6 py-4 border-b border-neutral-200/70 flex items-center justify-between">
                  <h2 className="text-sm font-medium text-neutral-900">Due flashcards</h2>
                  <Layers className="w-4 h-4 text-neutral-400" strokeWidth={1.5} />
                </div>

                {dueCards.length === 0 ? (
                  <div className="p-6 text-sm text-neutral-500">
                    All flashcards are reviewed and up to date.
                  </div>
                ) : (
                  <div className="divide-y divide-neutral-100">
                    {dueCards.slice(0, 6).map((card) => (
                      <div key={card.id} className="px-6 py-3.5 space-y-1">
                        <p className="text-xs font-medium text-neutral-900 line-clamp-2">
                          {card.front}
                        </p>
                        <p className="text-xs font-mono text-neutral-500 tabular-nums">
                          Rep {card.repetition_count} · Due{' '}
                          {card.next_review_at
                            ? new Date(card.next_review_at).toLocaleDateString()
                            : 'now'}
                        </p>
                      </div>
                    ))}
                    <div className="px-6 py-4">
                      <Link
                        href="/quizzes"
                        className="inline-flex items-center gap-1.5 text-xs font-medium text-blue-600 hover:text-blue-700 transition-colors duration-150 focus-ring rounded"
                      >
                        <span>Review due cards</span>
                        <ArrowRight className="w-3.5 h-3.5" strokeWidth={1.5} />
                      </Link>
                    </div>
                  </div>
                )}
              </Card>
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}
