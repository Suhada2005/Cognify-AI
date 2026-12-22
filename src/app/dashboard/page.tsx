'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  FileText,
  MessageSquare,
  HelpCircle,
  UploadCloud,
  ArrowRight,
  Layers,
  Clock,
  Loader2,
} from 'lucide-react';
import { AppShell } from '@/components/layout/AppShell';
import { PageHeader } from '@/components/common/PageHeader';
import { Card } from '@/components/common/Card';
import { Button } from '@/components/common/Button';
import { Youtube } from '@/components/common/YoutubeIcon';
import { useAuth } from '@/context/AuthContext';
import { cognifyApi, BackendDocumentListItem } from '@/lib/api';
import type { QuizItem, SpacedRepetitionSummary } from '@/types';

type SavedYouTubeNote = Awaited<ReturnType<typeof cognifyApi.listYouTubeNotes>>[number];

export default function DashboardPage() {
  const router = useRouter();
  const { isAuthenticated } = useAuth();
  const [loading, setLoading] = useState(true);
  const [documents, setDocuments] = useState<BackendDocumentListItem[]>([]);
  const [youtubeNotes, setYoutubeNotes] = useState<SavedYouTubeNote[]>([]);
  const [quizzes, setQuizzes] = useState<QuizItem[]>([]);
  const [dueCount, setDueCount] = useState(0);
  const [metrics, setMetrics] = useState<SpacedRepetitionSummary | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      cognifyApi.listDocuments().catch(() => [] as BackendDocumentListItem[]),
      cognifyApi.listYouTubeNotes().catch(() => [] as SavedYouTubeNote[]),
      cognifyApi.getQuizzes().catch(() => [] as QuizItem[]),
      cognifyApi.getDueFlashcards().catch(() => []),
      cognifyApi.getRetentionSummary().catch(() => null),
    ])
      .then(([docs, yt, qzs, due, ret]) => {
        if (!active) return;
        setDocuments(docs);
        setYoutubeNotes(yt);
        setQuizzes(qzs);
        setDueCount(due.length);
        setMetrics(ret);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [isAuthenticated]);

  const hasRealContent =
    documents.length > 0 ||
    youtubeNotes.length > 0 ||
    quizzes.length > 0 ||
    dueCount > 0 ||
    (metrics?.total_attempts ?? 0) > 0;

  const quickActions = [
    {
      title: 'Upload PDF',
      description: 'Extract text or run OCR on scanned pages',
      href: '/documents',
      icon: UploadCloud,
    },
    {
      title: 'YouTube notes',
      description: 'Synthesize structured notes from lectures',
      href: '/youtube',
      icon: Youtube,
    },
    {
      title: 'Study chat',
      description: 'Ask grounded questions with page citations',
      href: '/chat',
      icon: MessageSquare,
    },
    {
      title: 'Quizzes & flashcards',
      description: 'Practice recall and spaced repetition',
      href: '/quizzes',
      icon: HelpCircle,
    },
  ];

  const statItems = [
    {
      label: 'Documents',
      value: documents.length,
      meta: documents.length === 1 ? '1 file indexed' : `${documents.length} files indexed`,
    },
    {
      label: 'YouTube notes',
      value: youtubeNotes.length,
      meta: youtubeNotes.length === 1 ? '1 lecture saved' : `${youtubeNotes.length} lectures saved`,
    },
    {
      label: 'Quizzes completed',
      value: metrics?.total_attempts ?? 0,
      meta:
        metrics && metrics.total_attempts > 0
          ? `${Math.round(metrics.average_quiz_score)}% average score`
          : 'No attempts yet',
    },
    {
      label: 'Cards due',
      value: dueCount,
      meta:
        metrics && metrics.total_cards > 0
          ? `${metrics.mastered_count} of ${metrics.total_cards} mastered`
          : 'No decks yet',
      accent: dueCount > 0,
    },
  ];

  return (
    <AppShell>
      <div className="space-y-8">
        <PageHeader
          title="Study overview"
          description="Manage course documents, lecture transcripts, and active recall reviews"
          actions={
            <>
              <Button
                variant="outline"
                size="sm"
                onClick={() => router.push('/youtube')}
                leftIcon={<Youtube className="w-4 h-4" />}
              >
                Add YouTube video
              </Button>
              <Button
                variant="primary"
                size="sm"
                onClick={() => router.push('/documents')}
                leftIcon={<UploadCloud className="w-4 h-4" strokeWidth={1.5} />}
                className="bg-neutral-900 hover:bg-neutral-800 text-white"
              >
                Upload PDF
              </Button>
            </>
          }
        />

        {/* Quick Actions Row */}
        <section aria-label="Study actions">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {quickActions.map((action) => {
              const Icon = action.icon;
              return (
                <Link
                  key={action.title}
                  href={action.href}
                  className="group bg-white rounded-xl border border-neutral-200/80 p-5 hover:border-neutral-300 hover:bg-neutral-50/40 transition-colors duration-150 flex flex-col justify-between focus-ring"
                >
                  <div className="flex items-start gap-3">
                    <div className="w-8 h-8 rounded-lg bg-neutral-100 text-neutral-600 group-hover:text-blue-600 flex items-center justify-center shrink-0 transition-colors duration-150">
                      <Icon className="w-4 h-4" strokeWidth={1.5} />
                    </div>
                    <div className="min-w-0">
                      <h2 className="text-sm font-medium text-neutral-900">{action.title}</h2>
                      <p className="text-xs text-neutral-500 mt-1 leading-relaxed">
                        {action.description}
                      </p>
                    </div>
                  </div>
                  <div className="mt-4 pt-3 border-t border-neutral-100 flex items-center justify-between text-xs font-medium text-neutral-600 group-hover:text-neutral-900 transition-colors duration-150">
                    <span>Open workspace</span>
                    <ArrowRight className="w-3.5 h-3.5 text-neutral-400 group-hover:text-blue-600 transition-colors duration-150" strokeWidth={1.5} />
                  </div>
                </Link>
              );
            })}
          </div>
        </section>

        {loading ? (
          <Card className="flex items-center justify-center py-12">
            <div className="flex items-center gap-2.5 text-sm text-neutral-500">
              <Loader2 className="w-4 h-4 animate-spin text-blue-600" strokeWidth={1.5} />
              <span>Loading workspace data</span>
            </div>
          </Card>
        ) : !hasRealContent ? (
          <Card padding="lg">
            <div className="max-w-xl">
              <h2 className="text-base font-medium text-neutral-900">
                Your workspace is empty
              </h2>
              <p className="text-sm text-neutral-600 mt-1.5 leading-relaxed">
                Upload a course PDF or paste a YouTube lecture link to generate structured study notes, cited chat answers, and active recall quizzes.
              </p>
              <div className="mt-5 flex flex-wrap items-center gap-3">
                <Button
                  variant="primary"
                  size="md"
                  onClick={() => router.push('/documents')}
                  leftIcon={<UploadCloud className="w-4 h-4" strokeWidth={1.5} />}
                  className="bg-neutral-900 hover:bg-neutral-800 text-white"
                >
                  Upload your first PDF
                </Button>
                <Button
                  variant="outline"
                  size="md"
                  onClick={() => router.push('/youtube')}
                  leftIcon={<Youtube className="w-4 h-4" />}
                >
                  Process YouTube lecture
                </Button>
              </div>
            </div>
          </Card>
        ) : (
          <>
            {/* Compact Stat Row */}
            <section aria-label="Study statistics">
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
            </section>

            {/* Asymmetric Two-Column Workspace */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              {/* Recent Documents (8 cols) */}
              <Card className="lg:col-span-8" padding="none">
                <div className="px-6 py-4 border-b border-neutral-200/70 flex items-center justify-between">
                  <h2 className="text-sm font-medium text-neutral-900">Recent documents</h2>
                  <Link
                    href="/documents"
                    className="text-xs font-medium text-blue-600 hover:text-blue-700 transition-colors duration-150 focus-ring rounded"
                  >
                    View all
                  </Link>
                </div>

                {documents.length === 0 ? (
                  <div className="p-6 text-sm text-neutral-500">
                    No PDFs uploaded yet.{' '}
                    <Link href="/documents" className="text-blue-600 font-medium hover:underline">
                      Upload a PDF
                    </Link>
                  </div>
                ) : (
                  <div className="divide-y divide-neutral-100">
                    {documents.slice(0, 6).map((doc) => (
                      <Link
                        key={doc.id}
                        href="/documents"
                        className="px-6 py-3.5 flex items-center justify-between gap-4 hover:bg-neutral-50/80 transition-colors duration-150 focus-ring"
                      >
                        <div className="flex items-center gap-3 min-w-0">
                          <span className="w-4 flex items-center justify-center shrink-0">
                            <FileText className="w-4 h-4 text-neutral-500" strokeWidth={1.5} />
                          </span>
                          <span className="text-sm font-medium text-neutral-900 truncate">
                            {doc.original_filename}
                          </span>
                        </div>
                        <div className="flex items-center gap-4 shrink-0 text-xs font-mono text-neutral-500 tabular-nums">
                          <span>
                            {doc.page_count} {doc.page_count === 1 ? 'pg' : 'pgs'}
                          </span>
                          <span className="hidden sm:inline">
                            {doc.total_words.toLocaleString()} words
                          </span>
                          <ArrowRight className="w-3.5 h-3.5 text-neutral-400" strokeWidth={1.5} />
                        </div>
                      </Link>
                    ))}
                  </div>
                )}
              </Card>

              {/* Continue Studying (4 cols) */}
              <Card className="lg:col-span-4" padding="none">
                <div className="px-6 py-4 border-b border-neutral-200/70">
                  <h2 className="text-sm font-medium text-neutral-900">Continue studying</h2>
                </div>
                <div className="p-5 space-y-4">
                  <div className="p-3.5 rounded-lg bg-neutral-100/80 border border-neutral-200/60 flex items-start justify-between gap-3">
                    <div className="flex items-start gap-2.5 min-w-0">
                      <Layers className="w-4 h-4 text-blue-600 mt-0.5 shrink-0" strokeWidth={1.5} />
                      <div className="min-w-0">
                        <p className="text-sm font-medium text-neutral-900 tabular-nums">
                          {dueCount > 0 ? `${dueCount} flashcards due` : 'Reviews up to date'}
                        </p>
                        <p className="text-xs text-neutral-600 mt-0.5 leading-relaxed">
                          {dueCount > 0
                            ? 'Complete scheduled active recall'
                            : 'Generate a deck from any PDF or video'}
                        </p>
                      </div>
                    </div>
                    <Link
                      href="/quizzes"
                      className="text-xs font-medium text-blue-600 hover:text-blue-700 shrink-0 focus-ring rounded"
                    >
                      Open
                    </Link>
                  </div>

                  {youtubeNotes.length > 0 && (
                    <div className="space-y-2">
                      <p className="text-xs font-medium text-neutral-500">Recent YouTube notes</p>
                      <div className="space-y-1.5">
                        {youtubeNotes.slice(0, 3).map((yt) => (
                          <Link
                            key={yt.id}
                            href="/youtube"
                            className="flex items-center justify-between gap-2 px-3 py-2 rounded-lg border border-neutral-200/80 hover:bg-neutral-50 transition-colors duration-150 focus-ring"
                          >
                            <span className="text-xs font-medium text-neutral-800 truncate">
                              {yt.title}
                            </span>
                            <Clock className="w-3.5 h-3.5 text-neutral-400 shrink-0" strokeWidth={1.5} />
                          </Link>
                        ))}
                      </div>
                    </div>
                  )}

                  {metrics && metrics.total_attempts > 0 && (
                    <div className="pt-3 border-t border-neutral-100 flex items-center justify-between text-xs">
                      <span className="text-neutral-500">Average quiz accuracy</span>
                      <span className="font-mono font-medium text-neutral-900 tabular-nums">
                        {Math.round(metrics.average_quiz_score)}%
                      </span>
                    </div>
                  )}
                </div>
              </Card>
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}
