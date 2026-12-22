'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import {
  FileText,
  MessageSquare,
  HelpCircle,
  MoreVertical,
  Calendar,
  ExternalLink,
  Search,
} from 'lucide-react';
import { Youtube } from '@/components/common/YoutubeIcon';
import { DocumentItem } from '@/types';

interface RecentDocumentsProps {
  documents: DocumentItem[];
}

export function RecentDocuments({ documents }: RecentDocumentsProps) {
  const [filter, setFilter] = useState<'all' | 'pdf' | 'youtube'>('all');
  const [search, setSearch] = useState('');

  const filteredDocs = documents.filter((doc) => {
    const matchesFilter = filter === 'all' ? true : doc.type === filter;
    const matchesSearch =
      doc.title.toLowerCase().includes(search.toLowerCase()) ||
      doc.tags.some((t) => t.toLowerCase().includes(search.toLowerCase()));
    return matchesFilter && matchesSearch;
  });

  return (
    <div className="bg-white rounded-xl border border-slate-200 shadow-2xs overflow-hidden">
      {/* Header and Controls */}
      <div className="p-4 sm:p-5 border-b border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-900 tracking-tight">
            Recent Study Materials
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Indexed textbooks, papers, and lecture transcripts
          </p>
        </div>

        {/* Filter Tabs and Mini Search */}
        <div className="flex items-center gap-2 flex-wrap">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder="Filter list..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-8 pr-3 py-1 text-xs bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-1 focus:ring-blue-500 text-slate-850"
            />
          </div>

          <div className="flex bg-slate-100 p-0.5 rounded-lg text-xs font-medium">
            <button
              type="button"
              onClick={() => setFilter('all')}
              className={`px-2.5 py-1 rounded-md transition-colors ${
                filter === 'all'
                  ? 'bg-white text-slate-900 shadow-2xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              All
            </button>
            <button
              type="button"
              onClick={() => setFilter('pdf')}
              className={`px-2.5 py-1 rounded-md transition-colors ${
                filter === 'pdf'
                  ? 'bg-white text-slate-900 shadow-2xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              PDFs
            </button>
            <button
              type="button"
              onClick={() => setFilter('youtube')}
              className={`px-2.5 py-1 rounded-md transition-colors ${
                filter === 'youtube'
                  ? 'bg-white text-slate-900 shadow-2xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              YouTube
            </button>
          </div>

          <Link
            href="/documents"
            className="text-xs font-semibold text-blue-600 hover:text-blue-700 ml-1 inline-flex items-center gap-1"
          >
            <span>View All</span>
            <ExternalLink className="w-3 h-3" />
          </Link>
        </div>
      </div>

      {/* Document Items List */}
      <div className="divide-y divide-slate-100">
        {filteredDocs.length === 0 ? (
          <div className="p-8 text-center text-xs text-slate-500">
            No materials found matching criteria.
          </div>
        ) : (
          filteredDocs.map((doc) => (
            <div
              key={doc.id}
              className="p-4 hover:bg-slate-50/70 transition-colors flex flex-col md:flex-row md:items-center justify-between gap-3"
            >
              {/* Document Info */}
              <div className="flex items-start gap-3 min-w-0">
                <div
                  className={`w-9 h-9 rounded-lg flex items-center justify-center shrink-0 mt-0.5 ${
                    doc.type === 'pdf'
                      ? 'bg-blue-50 text-blue-600'
                      : 'bg-red-50 text-red-600'
                  }`}
                >
                  {doc.type === 'pdf' ? (
                    <FileText className="w-4 h-4" />
                  ) : (
                    <Youtube className="w-4 h-4" />
                  )}
                </div>

                <div className="min-w-0 space-y-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="text-sm font-semibold text-slate-900 hover:text-blue-600 transition-colors cursor-pointer truncate max-w-md">
                      {doc.title}
                    </span>
                    <span
                      className={`text-[10px] font-semibold uppercase px-1.5 py-0.5 rounded ${
                        doc.status === 'ready'
                          ? 'bg-emerald-50 text-emerald-700 border border-emerald-200/60'
                          : 'bg-amber-50 text-amber-700 border border-amber-200/60'
                      }`}
                    >
                      {doc.status}
                    </span>
                  </div>

                  <p className="text-xs text-slate-500 line-clamp-1">{doc.summarySnippet}</p>

                  <div className="flex items-center gap-3 text-[11px] text-slate-600 flex-wrap pt-0.5">
                    <span className="flex items-center gap-1">
                      <Calendar className="w-3 h-3 text-slate-400" />
                      {doc.dateAdded}
                    </span>
                    <span>•</span>
                    <span>{doc.pageCount ? `${doc.pageCount} pages` : doc.duration}</span>
                    {doc.fileSize && (
                      <>
                        <span>•</span>
                        <span>{doc.fileSize}</span>
                      </>
                    )}
                    <div className="hidden sm:flex items-center gap-1 ml-1">
                      {doc.tags.map((tag) => (
                        <span
                          key={tag}
                          className="bg-slate-100 text-slate-600 text-[10px] font-medium px-1.5 py-0.2 rounded"
                        >
                          #{tag}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>
              </div>

              {/* Action Buttons */}
              <div className="flex items-center gap-2 self-end md:self-center shrink-0">
                <Link
                  href={`/chat?docId=${doc.id}`}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:text-blue-600 bg-white hover:bg-slate-50 border border-slate-200 rounded-lg transition-colors shadow-2xs"
                  title="Ask AI questions about this document"
                >
                  <MessageSquare className="w-3.5 h-3.5 text-slate-500" />
                  <span>Chat</span>
                </Link>

                <Link
                  href={`/quizzes?docId=${doc.id}`}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:text-blue-600 bg-white hover:bg-slate-50 border border-slate-200 rounded-lg transition-colors shadow-2xs"
                  title="Generate a quiz on this document"
                >
                  <HelpCircle className="w-3.5 h-3.5 text-slate-500" />
                  <span>Quiz</span>
                </Link>

                <button
                  type="button"
                  className="p-1.5 text-slate-400 hover:text-slate-600 rounded-md hover:bg-slate-100"
                  aria-label="More options"
                >
                  <MoreVertical className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
