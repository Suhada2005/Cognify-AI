'use client';

import React from 'react';
import Link from 'next/link';
import { UploadCloud, Sparkles, BookOpen, ArrowRight } from 'lucide-react';
import { Youtube } from '@/components/common/YoutubeIcon';

interface EmptyStateViewProps {
  onSwitchToDemo: () => void;
}

export function EmptyStateView({ onSwitchToDemo }: EmptyStateViewProps) {
  return (
    <div className="space-y-6">
      {/* Onboarding Empty Banner */}
      <div className="bg-white rounded-2xl border border-slate-200 p-8 sm:p-12 text-center shadow-2xs">
        <div className="w-16 h-16 rounded-2xl bg-blue-50 text-blue-600 flex items-center justify-center mx-auto mb-5 shadow-xs">
          <BookOpen className="w-8 h-8" />
        </div>

        <h2 className="text-xl sm:text-2xl font-bold text-slate-900 tracking-tight">
          Welcome to Cognify AI!
        </h2>
        <p className="text-sm text-slate-500 max-w-lg mx-auto mt-2 leading-relaxed">
          Your personal AI study companion transforms dense textbooks, PDFs, and lecture
          videos into structured concept maps, revision flashcards, and instant recall quizzes.
        </p>

        {/* 3 Simple Setup Steps */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 max-w-3xl mx-auto my-8 text-left">
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200/80">
            <span className="w-6 h-6 rounded-full bg-blue-600 text-white text-xs font-bold flex items-center justify-center mb-3">
              1
            </span>
            <h3 className="text-xs font-semibold text-slate-900">Upload Course Material</h3>
            <p className="text-xs text-slate-500 mt-1">
              Add lecture PDFs or paste YouTube educational URLs.
            </p>
          </div>

          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200/80">
            <span className="w-6 h-6 rounded-full bg-blue-600 text-white text-xs font-bold flex items-center justify-center mb-3">
              2
            </span>
            <h3 className="text-xs font-semibold text-slate-900">Ask Questions & Synthesize</h3>
            <p className="text-xs text-slate-500 mt-1">
              Chat contextually with citations referencing exact slides and pages.
            </p>
          </div>

          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200/80">
            <span className="w-6 h-6 rounded-full bg-blue-600 text-white text-xs font-bold flex items-center justify-center mb-3">
              3
            </span>
            <h3 className="text-xs font-semibold text-slate-900">Master via Spaced Quizzes</h3>
            <p className="text-xs text-slate-500 mt-1">
              Generate active recall flashcards and automated practice tests.
            </p>
          </div>
        </div>

        {/* Action Buttons */}
        <div className="flex flex-col sm:flex-row items-center justify-center gap-3">
          <Link
            href="/documents"
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold rounded-lg shadow-sm transition-colors"
          >
            <UploadCloud className="w-4 h-4" />
            <span>Upload Your First PDF</span>
          </Link>

          <Link
            href="/youtube"
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 bg-white hover:bg-slate-50 text-slate-700 text-sm font-semibold rounded-lg border border-slate-300 shadow-2xs transition-colors"
          >
            <Youtube className="w-4 h-4 text-red-600" />
            <span>Import YouTube Lecture</span>
          </Link>

          <button
            type="button"
            onClick={onSwitchToDemo}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-4 py-2.5 text-blue-700 hover:text-blue-800 text-sm font-medium hover:bg-blue-50 rounded-lg transition-colors"
          >
            <Sparkles className="w-4 h-4" />
            <span>Preview with Sample Demo Data</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
}
