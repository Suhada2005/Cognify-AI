'use client';

import React, { useState, useEffect } from 'react';
import { AppShell } from '@/components/layout/AppShell';
import { EmptyState } from '@/components/common/EmptyState';
import { PageHeader } from '@/components/common/PageHeader';
import { useAuth } from '@/context/AuthContext';
import {
  TranscriptSnippet,
  VideoChapter,
  VideoDefinition,
  YouTubeFullProcessResponse,
} from '@/types';
import { cognifyApi } from '@/lib/api';
import {
  Sparkles,
  Clock,
  ExternalLink,
  ListOrdered,
  BookOpen,
  MessageSquare,
  HelpCircle,
  Copy,
  Check,
  FileText,
  AlertCircle,
  Download,
  Search,
  Play,
} from 'lucide-react';
import { Youtube } from '@/components/common/YoutubeIcon';
import Link from 'next/link';

interface ActiveVideoData {
  id: string;
  videoId: string;
  videoUrl: string;
  title: string;
  channelName: string;
  duration: string;
  totalWords?: number;
  totalSnippets?: number;
  summary: string;
  keyConcepts: string[];
  keyTakeaways: string[];
  definitions: VideoDefinition[];
  chapters: VideoChapter[];
  structuredNotesMarkdown: string;
  snippets: TranscriptSnippet[];
  aiStatusMessage?: string | null;
  isLive: boolean;
  publishedDate?: string;
}

function parseTimestampToSeconds(timestamp: string): number {
  const parts = timestamp.split(':').map((p) => parseInt(p, 10));
  if (parts.length === 2 && !isNaN(parts[0]) && !isNaN(parts[1])) {
    return parts[0] * 60 + parts[1];
  }
  if (parts.length === 3 && !isNaN(parts[0]) && !isNaN(parts[1]) && !isNaN(parts[2])) {
    return parts[0] * 3600 + parts[1] * 60 + parts[2];
  }
  return 0;
}

export default function YouTubeLearningPage() {
  const { isAuthenticated } = useAuth();
  const [urlInput, setUrlInput] = useState('');
  const [generateAiNotes, setGenerateAiNotes] = useState(true);
  const [loading, setLoading] = useState(false);
  const [loadingStatus, setLoadingStatus] = useState<string>('');
  const [copiedTime, setCopiedTime] = useState<string | null>(null);
  const [copiedNotes, setCopiedNotes] = useState(false);
  const [validationError, setValidationError] = useState('');
  const [apiError, setApiError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<'overview' | 'chapters' | 'notes' | 'transcript'>('overview');
  const [transcriptSearch, setTranscriptSearch] = useState('');

  // Video History
  const [videoList, setVideoList] = useState<ActiveVideoData[]>([]);
  const [activeVideo, setActiveVideo] = useState<ActiveVideoData | null>(null);

  useEffect(() => {
    cognifyApi.listYouTubeNotes().then((saved) => {
      if (!saved || saved.length === 0) return;
      const mapped: ActiveVideoData[] = saved.map((s) => ({
        id: s.id,
        videoId: s.video_id,
        videoUrl: s.video_url,
        title: s.title,
        channelName: 'Saved Lecture',
        duration: s.transcript?.duration_formatted || `${Math.floor(s.duration_seconds / 60)}m`,
        totalWords: s.transcript?.total_words,
        totalSnippets: s.transcript?.snippets?.length,
        summary: s.ai_notes?.concise_summary || '',
        keyConcepts: s.ai_notes?.key_concepts || [],
        keyTakeaways: s.ai_notes?.important_takeaways || [],
        definitions: s.ai_notes?.important_definitions || [],
        chapters: s.ai_notes?.timestamped_chapters || [],
        structuredNotesMarkdown: s.ai_notes?.structured_notes_markdown || '',
        snippets: s.transcript?.snippets || [],
        aiStatusMessage: null,
        isLive: true,
        publishedDate: s.created_at ? new Date(s.created_at).toLocaleDateString() : 'Saved',
      }));
      setVideoList(mapped);
      setActiveVideo(mapped[0]);
    }).catch(() => {});
  }, [isAuthenticated]);

  const validateUrl = (url: string): boolean => {
    const clean = url.trim();
    if (!clean) {
      setValidationError('Please enter a YouTube video URL or ID.');
      return false;
    }
    const isDomain =
      clean.includes('youtube.com') ||
      clean.includes('youtu.be') ||
      /^[0-9A-Za-z_-]{11}$/.test(clean);
    if (!isDomain) {
      setValidationError(
        'Please enter a valid YouTube link (e.g., https://www.youtube.com/watch?v=... or https://youtu.be/...)',
      );
      return false;
    }
    return true;
  };

  const handleProcessVideo = async (e: React.FormEvent) => {
    e.preventDefault();
    setValidationError('');
    setApiError(null);

    if (!validateUrl(urlInput)) return;

    setLoading(true);
    setLoadingStatus('Validating URL & extracting captions...');

    try {
      if (generateAiNotes) {
        setLoadingStatus('Retrieving transcript and synthesizing study notes...');
      }

      const res: YouTubeFullProcessResponse = await cognifyApi.processYouTubeVideo(
        urlInput.trim(),
        generateAiNotes,
      );

      const transcript = res.transcript;
      const aiNotes = res.ai_notes;

      const title = aiNotes?.concise_summary
        ? `Lecture: ${transcript.video_id}`
        : `YouTube Video: ${transcript.video_id}`;

      const chapters: VideoChapter[] =
        aiNotes?.timestamped_chapters && aiNotes.timestamped_chapters.length > 0
          ? aiNotes.timestamped_chapters
          : [
              { timestamp: '00:00', title: 'Video Start' },
              {
                timestamp: transcript.snippets[Math.floor(transcript.snippets.length / 2)]
                  ?.timestamp_formatted || '05:00',
                title: 'Midpoint Discussion',
              },
            ];

      const newRecord: ActiveVideoData = {
        id: `yt-live-${Date.now()}`,
        videoId: transcript.video_id,
        videoUrl: transcript.video_url,
        title,
        channelName: 'Live Ingested Lecture',
        duration: transcript.duration_formatted,
        totalWords: transcript.total_words,
        totalSnippets: transcript.total_snippets,
        summary:
          aiNotes?.concise_summary ||
          `Retrieved ${transcript.total_words} words across ${transcript.total_snippets} timestamped caption segments.`,
        keyConcepts: aiNotes?.key_concepts || ['Educational Video Ingestion', 'Timestamped Transcripts'],
        keyTakeaways:
          aiNotes?.important_takeaways && aiNotes.important_takeaways.length > 0
            ? aiNotes.important_takeaways
            : [
                `Full verbatim transcript extracted: ${transcript.total_words} words.`,
                `Duration of ingested captions: ${transcript.duration_formatted}.`,
              ],
        definitions: aiNotes?.important_definitions || [],
        chapters,
        structuredNotesMarkdown:
          aiNotes?.structured_notes_markdown ||
          `# ${title}\n\n## Transcript Summary\n${transcript.full_transcript_text.slice(0, 500)}...`,
        snippets: transcript.snippets,
        aiStatusMessage: res.ai_status_message,
        isLive: true,
        publishedDate: 'Just processed',
      };

      setVideoList([newRecord, ...videoList]);
      setActiveVideo(newRecord);
      setUrlInput('');
      setActiveTab('overview');
    } catch (err: unknown) {
      console.error('YouTube Processing Error:', err);
      const msg =
        err instanceof Error
          ? err.message
          : 'Could not process YouTube transcript. Ensure the video has closed captions/subtitles available.';
      setApiError(msg);
    } finally {
      setLoading(false);
      setLoadingStatus('');
    }
  };

  const copyTimestamp = (time: string) => {
    setCopiedTime(time);
    navigator.clipboard?.writeText(time);
    setTimeout(() => setCopiedTime(null), 2000);
  };

  const copyStructuredNotes = () => {
    if (!activeVideo) return;
    setCopiedNotes(true);
    navigator.clipboard?.writeText(activeVideo.structuredNotesMarkdown);
    setTimeout(() => setCopiedNotes(false), 2000);
  };

  const downloadNotesAsFile = () => {
    if (!activeVideo) return;
    const blob = new Blob([activeVideo.structuredNotesMarkdown], {
      type: 'text/markdown;charset=utf-8',
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${activeVideo.videoId}_study_notes.md`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const filteredSnippets = (activeVideo?.snippets ?? []).filter(
    (s) =>
      s.text.toLowerCase().includes(transcriptSearch.toLowerCase()) ||
      s.timestamp_formatted.includes(transcriptSearch),
  );

  return (
    <AppShell>
      <div className="space-y-6 max-w-7xl mx-auto">
        <PageHeader
          title="YouTube Notes"
          description="Extract video transcripts and synthesize structured study notes, chapters, and key concepts."
          actions={
            <div className="flex items-center gap-2">
              <Link
                href="/documents"
                className="inline-flex items-center gap-1.5 text-xs font-medium text-neutral-700 bg-white border border-neutral-300 hover:bg-neutral-50 px-3 py-2 rounded-lg transition-colors focus-ring"
              >
                <FileText className="w-3.5 h-3.5" />
                <span>Documents</span>
              </Link>
              <Link
                href="/chat"
                className="inline-flex items-center gap-1.5 text-xs font-medium text-blue-700 bg-blue-50 hover:bg-blue-100 px-3 py-2 rounded-lg border border-blue-200/70 transition-colors focus-ring"
              >
                <MessageSquare className="w-3.5 h-3.5" />
                <span>Study Chat</span>
              </Link>
            </div>
          }
        />

        {/* Input Card */}
        <div className="bg-white rounded-xl border border-neutral-200 p-6 shadow-sm">
          <form onSubmit={handleProcessVideo} className="space-y-4">
            <div className="flex items-center justify-between flex-wrap gap-2">
              <label htmlFor="yt-url" className="text-sm font-semibold text-neutral-900">
                Paste YouTube Lecture URL or Video ID
              </label>
              <div className="flex items-center gap-2">
                <label className="flex items-center gap-2 text-xs font-medium text-neutral-600 cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={generateAiNotes}
                    onChange={(e) => setGenerateAiNotes(e.target.checked)}
                    className="rounded border-neutral-300 text-blue-600 focus:ring-blue-500 w-4 h-4"
                  />
                  <span>Generate AI Study Notes</span>
                </label>
              </div>
            </div>

            <div className="flex flex-col sm:flex-row gap-3">
              <div className="relative flex-1">
                <Youtube className="w-5 h-5 text-red-500 absolute left-3.5 top-1/2 -tranneutral-y-1/2" />
                <input
                  id="yt-url"
                  type="text"
                  placeholder="https://www.youtube.com/watch?v=... or https://youtu.be/..."
                  value={urlInput}
                  onChange={(e) => {
                    setUrlInput(e.target.value);
                    if (validationError) setValidationError('');
                    if (apiError) setApiError(null);
                  }}
                  className="w-full pl-11 pr-4 py-2.5 text-sm bg-neutral-50 border border-neutral-200 rounded-xl focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 text-neutral-900 placeholder:text-neutral-400"
                />
              </div>

              <button
                type="submit"
                disabled={loading}
                className="inline-flex items-center justify-center gap-2 px-6 py-2.5 bg-blue-600 hover:bg-blue-700 disabled:bg-blue-400 text-white text-sm font-semibold rounded-xl shadow-xs transition-colors shrink-0"
              >
                {loading ? (
                  <>
                    <Sparkles className="w-4 h-4 animate-spin" />
                    <span>Processing Lecture...</span>
                  </>
                ) : (
                  <>
                    <Sparkles className="w-4 h-4" />
                    <span>Synthesize Notes</span>
                  </>
                )}
              </button>
            </div>

            {/* Progress Notification */}
            {loading && (
              <div className="p-3 bg-neutral-50 border border-neutral-200/80 rounded-lg flex items-center gap-2.5">
                <Sparkles className="w-4 h-4 text-blue-600 shrink-0 animate-spin" strokeWidth={1.5} />
                <span className="text-xs font-medium text-neutral-700">{loadingStatus}</span>
              </div>
            )}

            {/* Error Alerts */}
            {validationError && (
              <div className="p-3 bg-rose-50 border border-rose-200 rounded-xl flex items-center gap-2.5 text-xs text-rose-700 font-medium">
                <AlertCircle className="w-4 h-4 text-rose-500 shrink-0" />
                <span>{validationError}</span>
              </div>
            )}

            {apiError && (
              <div className="p-4 bg-amber-50 border border-amber-200 rounded-xl flex items-start gap-3 text-xs text-amber-900">
                <AlertCircle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                <div className="space-y-1">
                  <p className="font-semibold text-amber-800">Video Processing Notice</p>
                  <p className="text-amber-700 leading-relaxed">{apiError}</p>
                </div>
              </div>
            )}
          </form>
        </div>

        {/* AI Notice Banner if present on active video */}
        {activeVideo?.aiStatusMessage && (
          <div className="p-4 bg-sky-50 border border-sky-200 rounded-xl flex items-start gap-3 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
            <Sparkles className="w-4 h-4 text-sky-600 shrink-0 mt-0.5" />
            <div className="text-xs text-sky-900 space-y-1">
              <span className="font-semibold text-sky-950">AI Synthesis Notice:</span>
              <p className="text-sky-800 leading-relaxed">{activeVideo.aiStatusMessage}</p>
            </div>
          </div>
        )}

        {/* Video Explorer & Active Summary Layout */}
        {!activeVideo ? (
          <EmptyState
            icon={Play}
            title="No YouTube lectures processed yet"
            description="Paste any educational YouTube URL above to extract its transcript and generate structured study notes."
          />
        ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Left: Saved Video Lectures List (4 cols) */}
          <div className="lg:col-span-4 space-y-3">
            <div className="flex items-center justify-between px-1">
              <h2 className="text-sm font-semibold text-neutral-900">
                Processed Lectures ({videoList.length})
              </h2>
            </div>

            <div className="space-y-2.5 max-h-[820px] overflow-y-auto pr-1">
              {videoList.map((vid) => {
                const isActive = vid.id === activeVideo.id;
                return (
                  <div
                    key={vid.id}
                    onClick={() => {
                      setActiveVideo(vid);
                      setActiveTab('overview');
                    }}
                    className={`p-4 rounded-xl border transition-colors cursor-pointer ${
                      isActive
                        ? 'bg-blue-50/50 border-blue-400 shadow-xs ring-1 ring-blue-400/30'
                        : 'bg-white border-neutral-200 hover:border-neutral-300 hover:shadow-[0_1px_2px_rgba(0,0,0,0.03)]'
                    }`}
                  >
                    <div className="flex items-center justify-between text-xs text-neutral-500 mb-1.5">
                      <span className="font-medium text-neutral-700 truncate max-w-[170px]">
                        {vid.channelName}
                      </span>
                      <span className="flex items-center gap-1 font-mono text-[11px] text-neutral-600">
                        <Clock className="w-3 h-3 text-neutral-400" />
                        {vid.duration}
                      </span>
                    </div>

                    <h3 className="text-sm font-semibold text-neutral-900 line-clamp-2 leading-snug">
                      {vid.title}
                    </h3>

                    <div className="mt-3 flex items-center justify-between text-[11px] text-neutral-500">
                      <div className="flex items-center gap-1.5">
                        <span className="px-1.5 py-0.5 rounded bg-neutral-100 text-neutral-600 font-medium text-[10px]">
                          Saved
                        </span>
                        <span>{vid.publishedDate || 'Indexed'}</span>
                      </div>
                      <span className={`font-semibold ${isActive ? 'text-blue-600' : 'text-neutral-400'}`}>
                        {isActive ? 'Viewing' : 'Open'}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Right: Detailed Summary Viewer (8 cols) */}
          <div className="lg:col-span-8 space-y-4">
            <div className="bg-white rounded-xl border border-neutral-200 p-6 shadow-sm">
              {/* Header Info */}
              <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4 pb-5 border-b border-neutral-100">
                <div className="space-y-1.5">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="text-xs font-semibold px-2.5 py-0.5 rounded-md bg-red-50 text-red-600 border border-red-200/60 inline-flex items-center gap-1">
                      <Youtube className="w-3.5 h-3.5" />
                      {activeVideo.videoId}
                    </span>
                    <span className="text-xs text-neutral-500 font-medium">
                      {activeVideo.channelName}
                    </span>
                    <span className="text-xs font-mono text-neutral-400">
                      Duration: {activeVideo.duration}
                    </span>
                  </div>

                  <h2 className="text-xl font-medium text-neutral-900 tracking-tight">
                    {activeVideo.title}
                  </h2>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  <a
                    href={activeVideo.videoUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold text-neutral-700 bg-neutral-100 hover:bg-neutral-200 rounded-lg transition-colors shadow-[0_1px_2px_rgba(0,0,0,0.03)]"
                  >
                    <ExternalLink className="w-3.5 h-3.5" />
                    <span>Watch on YouTube</span>
                  </a>
                </div>
              </div>

              {/* Navigation Tabs */}
              <div className="flex items-center gap-2 pt-4 border-b border-neutral-100 overflow-x-auto">
                <button
                  type="button"
                  onClick={() => setActiveTab('overview')}
                  className={`pb-2.5 px-3 text-xs font-semibold border-b-2 transition-colors whitespace-nowrap flex items-center gap-1.5 ${
                    activeTab === 'overview'
                      ? 'border-blue-600 text-blue-600'
                      : 'border-transparent text-neutral-500 hover:text-neutral-800'
                  }`}
                >
                  <BookOpen className="w-3.5 h-3.5" />
                  <span>Overview & Concepts</span>
                </button>

                <button
                  type="button"
                  onClick={() => setActiveTab('chapters')}
                  className={`pb-2.5 px-3 text-xs font-semibold border-b-2 transition-colors whitespace-nowrap flex items-center gap-1.5 ${
                    activeTab === 'chapters'
                      ? 'border-blue-600 text-blue-600'
                      : 'border-transparent text-neutral-500 hover:text-neutral-800'
                  }`}
                >
                  <Clock className="w-3.5 h-3.5" />
                  <span>Chapters & Timeline ({activeVideo.chapters.length})</span>
                </button>

                <button
                  type="button"
                  onClick={() => setActiveTab('notes')}
                  className={`pb-2.5 px-3 text-xs font-semibold border-b-2 transition-colors whitespace-nowrap flex items-center gap-1.5 ${
                    activeTab === 'notes'
                      ? 'border-blue-600 text-blue-600'
                      : 'border-transparent text-neutral-500 hover:text-neutral-800'
                  }`}
                >
                  <FileText className="w-3.5 h-3.5" />
                  <span>Structured Notes (Markdown)</span>
                </button>

                <button
                  type="button"
                  onClick={() => setActiveTab('transcript')}
                  className={`pb-2.5 px-3 text-xs font-semibold border-b-2 transition-colors whitespace-nowrap flex items-center gap-1.5 ${
                    activeTab === 'transcript'
                      ? 'border-blue-600 text-blue-600'
                      : 'border-transparent text-neutral-500 hover:text-neutral-800'
                  }`}
                >
                  <ListOrdered className="w-3.5 h-3.5" />
                  <span>Full Transcript ({activeVideo.snippets.length})</span>
                </button>
              </div>

              {/* Tab 1: Overview & Concepts */}
              {activeTab === 'overview' && (
                <div className="py-6 space-y-6">
                  {/* Executive Summary */}
                  <div>
                    <h3 className="text-xs font-medium text-neutral-500 mb-2">
                      Executive Summary
                    </h3>
                    <div className="p-4 bg-neutral-50 border border-neutral-200/80 rounded-xl text-sm text-neutral-800 leading-relaxed">
                      {activeVideo.summary}
                    </div>
                  </div>

                  {/* Key Concepts Badges */}
                  {activeVideo.keyConcepts.length > 0 && (
                    <div>
                      <h3 className="text-xs font-medium text-neutral-500 mb-2">
                        Key Educational Concepts
                      </h3>
                      <div className="flex flex-wrap gap-2">
                        {activeVideo.keyConcepts.map((c, idx) => (
                          <span
                            key={idx}
                            className="inline-flex items-center gap-1 text-xs font-semibold text-blue-700 bg-blue-50 px-3 py-1 rounded-lg border border-blue-200/60"
                          >
                            <Sparkles className="w-3 h-3 text-blue-500" />
                            {c}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* High Yield Takeaways */}
                  <div>
                    <h3 className="text-xs font-medium text-neutral-500 mb-3 flex items-center gap-1.5">
                      <ListOrdered className="w-4 h-4 text-blue-600" />
                      Key Takeaways & Educational Insights
                    </h3>
                    <ul className="space-y-2.5">
                      {activeVideo.keyTakeaways.map((takeaway, idx) => (
                        <li key={idx} className="flex items-start gap-2.5 text-sm text-neutral-700">
                          <div className="w-5 h-5 rounded-full bg-blue-50 text-blue-600 font-medium text-xs flex items-center justify-center shrink-0 mt-0.5">
                            {idx + 1}
                          </div>
                          <span className="leading-relaxed">{takeaway}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  {/* Definitions */}
                  {activeVideo.definitions.length > 0 && (
                    <div>
                      <h3 className="text-xs font-medium text-neutral-500 mb-3 flex items-center gap-1.5">
                        <BookOpen className="w-4 h-4 text-indigo-600" />
                        Important Vocabulary & Definitions
                      </h3>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                        {activeVideo.definitions.map((d, idx) => (
                          <div
                            key={idx}
                            className="p-3.5 bg-neutral-50 border border-neutral-200/80 rounded-xl space-y-1"
                          >
                            <div className="flex items-center justify-between">
                              <span className="text-xs font-medium text-indigo-900">{d.term}</span>
                              {d.timestamp && (
                                <button
                                  type="button"
                                  onClick={() => copyTimestamp(d.timestamp!)}
                                  className="text-[11px] font-mono text-blue-600 hover:underline bg-white px-1.5 py-0.5 rounded border border-neutral-200"
                                >
                                  {d.timestamp}
                                </button>
                              )}
                            </div>
                            <p className="text-xs text-neutral-600 leading-relaxed">{d.definition}</p>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* Tab 2: Chapters & Timeline */}
              {activeTab === 'chapters' && (
                <div className="py-6 space-y-4">
                  <div className="flex items-center justify-between">
                    <p className="text-xs text-neutral-500">
                      Click any timestamp to jump to that moment on YouTube, or copy the timestamp marker.
                    </p>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {activeVideo.chapters.map((ch, idx) => {
                      const seconds = parseTimestampToSeconds(ch.timestamp);
                      const jumpUrl = `https://www.youtube.com/watch?v=${activeVideo.videoId}&t=${seconds}s`;

                      return (
                        <div
                          key={idx}
                          className="flex items-center justify-between p-3.5 rounded-xl bg-neutral-50 border border-neutral-200 hover:border-neutral-300 transition-colors"
                        >
                          <div className="min-w-0 flex items-center gap-2.5">
                            <a
                              href={jumpUrl}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="font-mono text-xs font-medium text-blue-700 bg-white hover:bg-blue-50 px-2 py-1 rounded border border-neutral-200 shadow-[0_1px_2px_rgba(0,0,0,0.03)] transition-colors shrink-0 flex items-center gap-1"
                              title="Jump to this time on YouTube"
                            >
                              <Play className="w-3 h-3 text-red-500 fill-red-500" />
                              {ch.timestamp}
                            </a>
                            <span className="text-xs font-medium text-neutral-800 truncate">
                              {ch.title}
                            </span>
                          </div>

                          <button
                            type="button"
                            onClick={() => copyTimestamp(ch.timestamp)}
                            className="text-neutral-400 hover:text-neutral-700 p-1 rounded transition-colors"
                            title="Copy timestamp"
                          >
                            {copiedTime === ch.timestamp ? (
                              <Check className="w-3.5 h-3.5 text-emerald-600" />
                            ) : (
                              <Copy className="w-3.5 h-3.5" />
                            )}
                          </button>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* Tab 3: Structured Markdown Notes */}
              {activeTab === 'notes' && (
                <div className="py-6 space-y-4">
                  <div className="flex items-center justify-between flex-wrap gap-2 pb-2">
                    <span className="text-xs font-semibold text-neutral-700">
                      Synthesized Markdown Study Guide
                    </span>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={copyStructuredNotes}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold text-neutral-700 bg-neutral-100 hover:bg-neutral-200 rounded-lg transition-colors border border-neutral-200"
                      >
                        {copiedNotes ? (
                          <>
                            <Check className="w-3.5 h-3.5 text-emerald-600" />
                            <span>Copied!</span>
                          </>
                        ) : (
                          <>
                            <Copy className="w-3.5 h-3.5" />
                            <span>Copy Markdown</span>
                          </>
                        )}
                      </button>

                      <button
                        type="button"
                        onClick={downloadNotesAsFile}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold text-blue-700 bg-blue-50 hover:bg-blue-100 rounded-lg transition-colors border border-blue-200/60"
                      >
                        <Download className="w-3.5 h-3.5" />
                        <span>Download .md</span>
                      </button>
                    </div>
                  </div>

                  <div className="p-5 bg-neutral-900 text-neutral-100 rounded-xl font-mono text-xs overflow-x-auto whitespace-pre-wrap leading-relaxed max-h-[550px]">
                    {activeVideo.structuredNotesMarkdown}
                  </div>
                </div>
              )}

              {/* Tab 4: Raw Transcript */}
              {activeTab === 'transcript' && (
                <div className="py-6 space-y-4">
                  <div className="flex items-center justify-between flex-wrap gap-2">
                    <div className="relative flex-1 max-w-sm">
                      <Search className="w-4 h-4 text-neutral-400 absolute left-3 top-1/2 -tranneutral-y-1/2" />
                      <input
                        type="text"
                        placeholder="Search transcript text or time..."
                        value={transcriptSearch}
                        onChange={(e) => setTranscriptSearch(e.target.value)}
                        className="w-full pl-9 pr-3 py-1.5 text-xs bg-neutral-50 border border-neutral-200 rounded-lg focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-500 text-neutral-900"
                      />
                    </div>
                    <span className="text-xs text-neutral-400">
                      Showing {filteredSnippets.length} of {activeVideo.snippets.length} segments
                    </span>
                  </div>

                  <div className="space-y-2 max-h-[550px] overflow-y-auto pr-1">
                    {filteredSnippets.length === 0 ? (
                      <div className="p-8 text-center text-xs text-neutral-400 bg-neutral-50 rounded-xl">
                        No transcript segments match &quot;{transcriptSearch}&quot;.
                      </div>
                    ) : (
                      filteredSnippets.map((s, idx) => {
                        const seconds = parseTimestampToSeconds(s.timestamp_formatted);
                        const jumpUrl = `https://www.youtube.com/watch?v=${activeVideo.videoId}&t=${seconds}s`;

                        return (
                          <div
                            key={idx}
                            className="p-3 bg-neutral-50 hover:bg-neutral-100/80 rounded-xl border border-neutral-200/70 flex items-start gap-3 transition-colors text-xs"
                          >
                            <a
                              href={jumpUrl}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="font-mono text-[11px] font-semibold text-blue-600 bg-white px-2 py-0.5 rounded border border-neutral-200 shrink-0 hover:bg-blue-50"
                              title="Play on YouTube"
                            >
                              [{s.timestamp_formatted}]
                            </a>
                            <p className="text-neutral-800 leading-relaxed flex-1">{s.text}</p>
                          </div>
                        );
                      })
                    )}
                  </div>
                </div>
              )}

              {/* Study Action Footer */}
              <div className="pt-5 border-t border-neutral-100 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <Link
                    href={`/chat?query=Summarize+${encodeURIComponent(activeVideo.title)}`}
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-blue-600 text-white text-xs font-semibold rounded-xl hover:bg-blue-700 transition-colors shadow-[0_1px_2px_rgba(0,0,0,0.03)]"
                  >
                    <MessageSquare className="w-3.5 h-3.5" />
                    <span>Chat With Transcript</span>
                  </Link>

                  <Link
                    href={`/quizzes?topic=${encodeURIComponent(activeVideo.title)}`}
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-neutral-100 text-neutral-800 text-xs font-semibold rounded-xl hover:bg-neutral-200 transition-colors"
                  >
                    <HelpCircle className="w-3.5 h-3.5" />
                    <span>Generate Video Quiz</span>
                  </Link>
                </div>
              </div>
            </div>
          </div>
        </div>
        )}
      </div>
    </AppShell>
  );
}
