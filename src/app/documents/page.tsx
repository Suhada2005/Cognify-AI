'use client';

import React, { useState, useEffect } from 'react';
import { AppShell } from '@/components/layout/AppShell';
import { PageHeader } from '@/components/common/PageHeader';
import { useAuth } from '@/context/AuthContext';
import { DocumentItem } from '@/types';
import {
  cognifyApi,
  ApiError,
  AIServiceErrorDetail,
  BackendDocumentResponse,
  DocumentSummaryResponse,
  StudyNotesResponse,
  AIStatusResponse,
} from '@/lib/api';
import {
  FileText,
  UploadCloud,
  Search,
  Filter,
  Calendar,
  MessageSquare,
  HelpCircle,
  Trash2,
  CheckCircle2,
  AlertCircle,
  AlertTriangle,
  Tag,
  BookOpen,
  X,
  Sparkles,
  Copy,
  Check,
  FileCheck2,
  RefreshCw,
  KeyRound,
  Download,
} from 'lucide-react';
import Link from 'next/link';

export default function DocumentsPage() {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [search, setSearch] = useState('');
  const [selectedTag, setSelectedTag] = useState<string>('all');
  const [isUploading, setIsUploading] = useState(false);
  const [pollingDocId, setPollingDocId] = useState<string | null>(null);
  const [uploadSuccessInfo, setUploadSuccessInfo] = useState<BackendDocumentResponse | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [dragActive, setDragActive] = useState(false);

  // AI Workspace State
  const [activeWorkspaceDoc, setActiveWorkspaceDoc] = useState<DocumentItem | null>(null);
  const [activeExtractedPages, setActiveExtractedPages] = useState<BackendDocumentResponse | null>(null);
  const [workspaceTab, setWorkspaceTab] = useState<'summary' | 'notes' | 'pages'>('summary');
  
  // AI Results Cache
  const [summaryData, setSummaryData] = useState<DocumentSummaryResponse | null>(null);
  const [notesData, setNotesData] = useState<StudyNotesResponse | null>(null);
  const [isGeneratingAI, setIsGeneratingAI] = useState(false);
  const [aiError, setAiError] = useState<(AIServiceErrorDetail & { detail?: string }) | null>(null);
  const [aiStatus, setAiStatus] = useState<AIStatusResponse | null>(null);
  const [copiedNotes, setCopiedNotes] = useState(false);
  const [uploadLimitMb, setUploadLimitMb] = useState<number | null>(null);

  const { isAuthenticated } = useAuth();

  // Check AI provider readiness, backend config, and load persisted documents on mount
  useEffect(() => {
    cognifyApi.getAIStatus().then(setAiStatus).catch(() => {});
    cognifyApi.checkHealth().then((h) => setUploadLimitMb(h.upload_limit_mb ?? null)).catch(() => {});
    cognifyApi.listDocuments().then((backendDocs) => {
      const mapped: DocumentItem[] = backendDocs.map((d) => ({
        id: d.id,
        title: d.original_filename.replace(/\.[^/.]+$/, ''),
        type: 'pdf',
        fileSize: `${(d.file_size_bytes / 1024).toFixed(1)} KB`,
        pageCount: d.page_count,
        dateAdded: d.created_at ? new Date(d.created_at).toLocaleDateString() : 'Uploaded',
        status: 'ready',
        tags: d.is_scanned ? ['Scanned PDF', 'OCR Needed'] : ['Saved PDF', 'PyMuPDF'],
        summarySnippet: `${d.total_words.toLocaleString()} words extracted across ${d.page_count} pages.`,
        keyTopics: d.is_scanned
          ? ['Scanned Page', 'Raster Images']
          : ['Page Text Extracted', `${d.total_words} Words`, `${d.total_characters} Chars`],
      }));
      setDocuments(mapped);
    }).catch(() => {});
  }, [isAuthenticated]);

  useEffect(() => {
    if (!pollingDocId) return;
    let active = true;

    const pollOnce = async () => {
      try {
        const updated = await cognifyApi.getDocument(pollingDocId);
        if (!active) return;

        setUploadSuccessInfo((prev) => (prev?.id === updated.id ? updated : prev));
        setActiveExtractedPages((prev) => (prev?.id === updated.id ? updated : prev));

        const firstNonEmpty = updated.pages.find((p) => p.text && p.text.trim().length > 0);
        const snippet = firstNonEmpty
          ? firstNonEmpty.text.slice(0, 180).replace(/\s+/g, ' ') + '...'
          : updated.ocr_note || 'Processing OCR...';

        setDocuments((prev) =>
          prev.map((d) =>
            d.id === updated.id
              ? {
                  ...d,
                  summarySnippet: snippet,
                  tags:
                    updated.ocr_status === 'completed'
                      ? ['OCR Completed', 'PyMuPDF']
                      : updated.ocr_status === 'failed'
                        ? ['OCR Failed']
                        : ['Scanned PDF', 'OCR Running'],
                  keyTopics: [
                    `${updated.total_words} Words`,
                    `${updated.total_characters} Chars`,
                    updated.ocr_status === 'completed'
                      ? 'OCR Ready'
                      : `OCR ${updated.ocr_pages_done ?? 0}/${updated.ocr_pages_total ?? 0}`,
                  ],
                }
              : d
          )
        );

        if (updated.ocr_status === 'completed' || updated.ocr_status === 'failed') {
          setPollingDocId(null);
        }
      } catch {
        // Stop polling if document is missing (404) or unreachable
        if (active) setPollingDocId(null);
      }
    };

    const intervalId = setInterval(() => {
      void pollOnce();
    }, 3000);

    return () => {
      active = false;
      clearInterval(intervalId);
    };
  }, [pollingDocId]);

  const allTags = Array.from(new Set(documents.flatMap((d) => d.tags)));

  const filteredDocs = documents.filter((doc) => {
    const matchesSearch =
      doc.title.toLowerCase().includes(search.toLowerCase()) ||
      doc.summarySnippet.toLowerCase().includes(search.toLowerCase());
    const matchesTag = selectedTag === 'all' || doc.tags.includes(selectedTag);
    return matchesSearch && matchesTag;
  });

  const handleProcessFile = async (file: File) => {
    if (uploadLimitMb && file.size > uploadLimitMb * 1024 * 1024) {
      setUploadError(`Selected file exceeds the configured upload limit of ${uploadLimitMb} MB.`);
      return;
    }

    setIsUploading(true);
    setUploadError(null);
    setUploadSuccessInfo(null);

    try {
      const res: BackendDocumentResponse = await cognifyApi.uploadDocument(file);

      const isOcrRunning = res.ocr_status === 'pending' || res.ocr_status === 'processing';
      const snippet = res.pages.length > 0 && res.pages[0].text
        ? res.pages[0].text.slice(0, 180).replace(/\s+/g, ' ') + '...'
        : isOcrRunning
          ? `Running background OCR (0/${res.ocr_pages_total ?? res.page_count} pages)...`
          : 'Text extracted via PyMuPDF backend.';

      const newDoc: DocumentItem = {
        id: res.id,
        title: res.metadata.title || res.original_filename.replace(/\.[^/.]+$/, ''),
        type: 'pdf',
        fileSize: res.file_size_formatted,
        pageCount: res.page_count,
        dateAdded: 'Just now',
        status: 'ready',
        tags: isOcrRunning ? ['Scanned PDF', 'OCR Running'] : res.is_scanned ? ['Scanned PDF'] : ['FastAPI Extracted', 'PyMuPDF'],
        summarySnippet: snippet,
        keyTopics: isOcrRunning
          ? [`OCR 0/${res.ocr_pages_total ?? res.page_count}`, 'Background Processing']
          : ['Page Text Extracted', `${res.total_words} Words`, `${res.total_characters} Chars`],
      };

      setDocuments((prev) => [newDoc, ...prev]);
      setUploadSuccessInfo(res);
      setActiveExtractedPages(res);
      setActiveWorkspaceDoc(newDoc);
      setWorkspaceTab('summary');

      if (isOcrRunning) {
        setPollingDocId(res.id);
      }
    } catch (err: unknown) {
      setUploadError(err instanceof Error ? err.message : 'An error occurred while communicating with the backend.');
    } finally {
      setIsUploading(false);
    }
  };

  const handleOpenWorkspace = async (doc: DocumentItem, initialTab: 'summary' | 'notes' | 'pages') => {
    setActiveWorkspaceDoc(doc);
    setWorkspaceTab(initialTab);
    setAiError(null);
    setSummaryData(null);
    setNotesData(null);

    // If it's a backend-uploaded document (UUID), fetch its extracted pages with auth
    if (doc.id.length > 10 && doc.id.includes('-')) {
      try {
        const res = await cognifyApi.getDocument(doc.id);
        if (res.pages) setActiveExtractedPages(res);
      } catch {
        // Fallback
      }
    }

    if (initialTab === 'summary') {
      triggerGenerateSummary(doc.id);
    } else if (initialTab === 'notes') {
      triggerGenerateNotes(doc.id);
    }
  };

  const formatAIError = (err: unknown, fallback: string): AIServiceErrorDetail => {
    if (err instanceof ApiError && err.data && typeof err.data === 'object') {
      return err.data;
    }
    return { message: err instanceof Error ? err.message : fallback };
  };

  const triggerGenerateSummary = async (docId: string, forceRefresh: boolean = false) => {
    setIsGeneratingAI(true);
    setAiError(null);
    try {
      const summary = await cognifyApi.generateDocumentSummary(docId, forceRefresh);
      setSummaryData(summary);
    } catch (err: unknown) {
      setAiError(formatAIError(err, 'AI generation failed'));
    } finally {
      setIsGeneratingAI(false);
    }
  };

  const triggerGenerateNotes = async (docId: string, forceRefresh: boolean = false) => {
    setIsGeneratingAI(true);
    setAiError(null);
    try {
      const notes = await cognifyApi.generateStudyNotes(docId, forceRefresh);
      setNotesData(notes);
    } catch (err: unknown) {
      setAiError(formatAIError(err, 'AI notes generation failed'));
    } finally {
      setIsGeneratingAI(false);
    }
  };

  const handleCopyNotes = (text: string) => {
    navigator.clipboard.writeText(text);
    setCopiedNotes(true);
    setTimeout(() => setCopiedNotes(false), 2500);
  };

  const handleDownloadNotes = (title: string, markdown: string) => {
    const blob = new Blob([markdown], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${title.replace(/[^a-z0-9-_]+/gi, '_')}_notes.md`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const handleDelete = async (id: string) => {
    if (id.length > 10 && id.includes('-')) {
      try {
        await cognifyApi.deleteDocument(id);
      } catch (err: unknown) {
        setUploadError(err instanceof Error ? err.message : 'Failed to delete document from server.');
        return;
      }
    }
    setDocuments((prev) => prev.filter((d) => d.id !== id));
    if (activeWorkspaceDoc?.id === id) {
      setActiveWorkspaceDoc(null);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Documents"
          description="Upload PDFs to extract text or run OCR, generate summaries, and build structured study notes."
          actions={
            <div className="flex items-center gap-2">
              {aiStatus && (
                <span
                  className={`text-xs font-medium px-2.5 py-1 rounded-lg border ${
                    aiStatus.is_configured
                      ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                      : 'bg-amber-50 text-amber-700 border-amber-200'
                  }`}
                >
                  {aiStatus.is_configured ? `AI Ready (${aiStatus.provider})` : 'AI Key Not Set'}
                </span>
              )}
              <span className="text-xs font-medium px-2.5 py-1 rounded-lg bg-neutral-100 text-neutral-700 border border-neutral-200">
                {documents.length} {documents.length === 1 ? 'Document' : 'Documents'}
              </span>
            </div>
          }
        />

        {/* Upload Dropzone Card */}
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragActive(false);
            const file = e.dataTransfer.files?.[0];
            if (file) handleProcessFile(file);
          }}
          className={`relative p-8 bg-white rounded-xl border-2 border-dashed transition-colors duration-200 text-center ${
            dragActive
              ? 'border-blue-500 bg-blue-50/40'
              : 'border-neutral-300 hover:border-blue-400'
          }`}
        >
          <input
            type="file"
            id="pdf-upload"
            accept=".pdf"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) handleProcessFile(file);
              e.target.value = '';
            }}
            className="hidden"
            disabled={isUploading}
          />

          <div className="w-14 h-14 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center mx-auto mb-3 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
            <UploadCloud className="w-7 h-7" />
          </div>

          <label
            htmlFor="pdf-upload"
            className="cursor-pointer inline-flex items-center gap-1.5 text-sm font-semibold text-blue-600 hover:text-blue-700 focus:outline-none"
          >
            <span>Click to upload a PDF</span>
            <span className="text-neutral-500 font-normal">or drag & drop</span>
          </label>

          <p className="text-xs text-neutral-400 mt-1">
            Standard PDF format (.pdf){uploadLimitMb ? ` (Max ${uploadLimitMb} MB)` : ' with no file size limits'}. Validated via PyMuPDF backend.
          </p>

          {isUploading && (
            <div className="mt-4 max-w-md mx-auto space-y-2 p-3 rounded-xl bg-blue-50/70 border border-blue-200/70">
              <div className="flex items-center justify-between text-xs text-neutral-700">
                <span>Uploading PDF & checking selectable text...</span>
                <span className="font-semibold text-blue-700">Uploading</span>
              </div>
              <div className="w-full bg-neutral-200 rounded-full h-1.5 overflow-hidden">
                <div className="bg-blue-600 h-1.5 rounded-full w-3/4" />
              </div>
            </div>
          )}

          {/* Success Banner & Live Background OCR Progress */}
          {uploadSuccessInfo && (
            <div className="mt-4 text-left p-4 bg-emerald-50/90 border border-emerald-200 rounded-xl space-y-2.5 max-w-xl mx-auto">
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2 text-xs font-medium text-emerald-900">
                  <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                  <span>
                    {uploadSuccessInfo.ocr_status === 'pending' || uploadSuccessInfo.ocr_status === 'processing'
                      ? `Uploaded: ${uploadSuccessInfo.original_filename}`
                      : `Successfully processed: ${uploadSuccessInfo.original_filename}`}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={uploadSuccessInfo.ocr_status === 'pending' || uploadSuccessInfo.ocr_status === 'processing'}
                    onClick={() => {
                      const doc = documents.find((d) => d.id === uploadSuccessInfo.id);
                      if (doc) handleOpenWorkspace(doc, 'summary');
                    }}
                    className="text-xs font-medium text-blue-700 bg-white px-2.5 py-1 rounded border border-blue-200 hover:bg-blue-50 disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    Generate AI Summary
                  </button>
                </div>
              </div>

              {(uploadSuccessInfo.ocr_status === 'pending' || uploadSuccessInfo.ocr_status === 'processing') && (
                <div className="p-3 rounded-lg bg-blue-50 border border-blue-200 space-y-1.5">
                  <div className="flex items-center justify-between text-xs font-semibold text-blue-900">
                    <span>
                      Running OCR: {uploadSuccessInfo.ocr_pages_done ?? 0}/
                      {uploadSuccessInfo.ocr_pages_total || uploadSuccessInfo.page_count} pages
                    </span>
                    <span className="text-[11px] font-medium text-blue-700">
                      {Math.round(
                        ((uploadSuccessInfo.ocr_pages_done ?? 0) /
                          Math.max(1, uploadSuccessInfo.ocr_pages_total || uploadSuccessInfo.page_count)) *
                          100
                      )}
                      %
                    </span>
                  </div>
                  <div className="w-full bg-blue-100 rounded-full h-1.5 overflow-hidden">
                    <div
                      className="bg-blue-600 h-1.5 rounded-full transition-colors duration-300"
                      style={{
                        width: `${Math.max(
                          5,
                          Math.round(
                            ((uploadSuccessInfo.ocr_pages_done ?? 0) /
                              Math.max(1, uploadSuccessInfo.ocr_pages_total || uploadSuccessInfo.page_count)) *
                              100
                          )
                        )}%`,
                      }}
                    />
                  </div>
                </div>
              )}

              {uploadSuccessInfo.ocr_status === 'failed' && (
                <div className="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-800 flex items-center gap-2">
                  <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
                  <span>OCR failed: {uploadSuccessInfo.ocr_error || 'Unexpected OCR processing error.'}</span>
                </div>
              )}

              <div className="text-[11px] text-emerald-800 flex flex-wrap gap-x-4 gap-y-1">
                <span><strong>Pages:</strong> {uploadSuccessInfo.page_count}</span>
                <span><strong>Words:</strong> {uploadSuccessInfo.total_words}</span>
                <span><strong>Characters:</strong> {uploadSuccessInfo.total_characters}</span>
                <span><strong>Size:</strong> {uploadSuccessInfo.file_size_formatted}</span>
              </div>

              {uploadSuccessInfo.is_scanned && (
                <div className="p-2.5 bg-amber-50 border border-amber-200 rounded-lg text-xs text-amber-900 flex items-start gap-2">
                  <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                  <p>{uploadSuccessInfo.ocr_note}</p>
                </div>
              )}
            </div>
          )}

          {/* Upload Error Banner */}
          {uploadError && (
            <div className="mt-4 p-3 bg-rose-50 border border-rose-200 rounded-xl max-w-xl mx-auto flex items-start gap-2.5 text-left text-xs text-rose-800">
              <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
              <div className="flex-1">
                <p className="font-semibold text-rose-900">Upload Validation Error</p>
                <p className="mt-0.5">{uploadError}</p>
              </div>
              <button
                type="button"
                onClick={() => setUploadError(null)}
                className="text-rose-400 hover:text-rose-600"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          )}
        </div>

        {/* AI STUDY WORKSPACE MODAL */}
        {activeWorkspaceDoc && (
          <div className="fixed inset-0 z-50 bg-neutral-900/50 backdrop-blur-xs flex items-center justify-center p-3 sm:p-5">
            <div className="bg-white rounded-xl max-w-4xl w-full max-h-[90vh] flex flex-col shadow-2xl border border-neutral-200 overflow-hidden">
              {/* Workspace Header */}
              <div className="p-4 sm:p-5 border-b border-neutral-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-neutral-50">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-medium text-blue-700 bg-blue-100 px-2 py-0.5 rounded">
                      Cognify AI Study Hub
                    </span>
                    <span className="text-xs text-neutral-500 font-medium">
                      {activeWorkspaceDoc.fileSize} • {activeWorkspaceDoc.pageCount || activeExtractedPages?.page_count || 1} Pages
                    </span>
                  </div>
                  <h3 className="text-base font-medium text-neutral-900 truncate mt-1">
                    {activeWorkspaceDoc.title}
                  </h3>
                </div>

                <div className="flex items-center gap-2 self-end sm:self-center">
                  <button
                    type="button"
                    onClick={() => setActiveWorkspaceDoc(null)}
                    className="p-1.5 text-neutral-400 hover:text-neutral-600 hover:bg-neutral-200 rounded-lg"
                    aria-label="Close dialog"
                  >
                    <X className="w-5 h-5" />
                  </button>
                </div>
              </div>

              {/* Workspace Navigation Tabs */}
              <div className="px-5 border-b border-neutral-200 flex items-center justify-between bg-white overflow-x-auto">
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setWorkspaceTab('summary');
                      if (!summaryData && activeWorkspaceDoc) {
                        triggerGenerateSummary(activeWorkspaceDoc.id);
                      }
                    }}
                    className={`py-3 px-3 text-xs font-medium border-b-2 flex items-center gap-1.5 transition-colors whitespace-nowrap ${
                      workspaceTab === 'summary'
                        ? 'border-blue-600 text-blue-700'
                        : 'border-transparent text-neutral-500 hover:text-neutral-800'
                    }`}
                  >
                    <Sparkles className="w-3.5 h-3.5" />
                    <span>Executive Summary</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      setWorkspaceTab('notes');
                      if (!notesData && activeWorkspaceDoc) {
                        triggerGenerateNotes(activeWorkspaceDoc.id);
                      }
                    }}
                    className={`py-3 px-3 text-xs font-medium border-b-2 flex items-center gap-1.5 transition-colors whitespace-nowrap ${
                      workspaceTab === 'notes'
                        ? 'border-blue-600 text-blue-700'
                        : 'border-transparent text-neutral-500 hover:text-neutral-800'
                    }`}
                  >
                    <FileCheck2 className="w-3.5 h-3.5" />
                    <span>Structured Study Notes</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setWorkspaceTab('pages')}
                    className={`py-3 px-3 text-xs font-medium border-b-2 flex items-center gap-1.5 transition-colors whitespace-nowrap ${
                      workspaceTab === 'pages'
                        ? 'border-blue-600 text-blue-700'
                        : 'border-transparent text-neutral-500 hover:text-neutral-800'
                    }`}
                  >
                    <BookOpen className="w-3.5 h-3.5" />
                    <span>Extracted PDF Pages</span>
                  </button>
                </div>

                {workspaceTab === 'notes' && notesData && (
                  <button
                    type="button"
                    onClick={() => handleCopyNotes(notesData.formatted_notes_markdown)}
                    className="inline-flex items-center gap-1 px-3 py-1 bg-neutral-100 hover:bg-neutral-200 text-neutral-800 text-xs font-semibold rounded-lg transition-colors"
                  >
                    {copiedNotes ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
                    <span>{copiedNotes ? 'Copied to Clipboard!' : 'Copy Notes'}</span>
                  </button>
                )}
              </div>

              {/* Workspace Content Body */}
              <div className="p-4 sm:p-6 overflow-y-auto space-y-4 flex-1">
                {/* Loading State */}
                {isGeneratingAI && (
                  <div className="py-16 text-center space-y-3">
                    <div className="w-12 h-12 rounded-full bg-blue-50 text-blue-600 flex items-center justify-center mx-auto animate-spin">
                      <RefreshCw className="w-6 h-6" />
                    </div>
                    <h4 className="text-sm font-medium text-neutral-900">
                      Synthesizing Document with LLM...
                    </h4>
                    <p className="text-xs text-neutral-500 max-w-sm mx-auto">
                      Extracting core concepts, formatting page citations, and generating grounded study materials.
                    </p>
                  </div>
                )}

                {/* Missing Key / Error Banner */}
                {!isGeneratingAI && aiError && (
                  <div className="p-5 bg-amber-50/80 border border-amber-200 rounded-xl space-y-3 text-left">
                    <div className="flex items-start gap-2.5">
                      <KeyRound className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" />
                      <div className="flex-1 space-y-1">
                        <h4 className="text-sm font-medium text-amber-900">
                          {aiError.error === 'AI_KEY_NOT_CONFIGURED'
                            ? 'LLM API Key Configuration Required'
                            : 'AI Generation Error'}
                        </h4>
                        <p className="text-xs text-amber-800 leading-relaxed">
                          {aiError.message || aiError.detail || 'An error occurred during AI processing.'}
                        </p>
                      </div>
                    </div>

                    {aiError.setup_guide && (
                      <div className="p-3 bg-white rounded-lg border border-amber-200 text-xs space-y-1.5 font-mono text-neutral-800">
                        <p className="font-sans font-semibold text-neutral-700">Setup Instructions:</p>
                        <p className="text-neutral-600">{aiError.setup_guide}</p>
                        <p className="text-[11px] text-neutral-500 font-sans">
                          Supported providers: OpenAI (OPENAI_API_KEY) or Google Gemini (GEMINI_API_KEY).
                        </p>
                      </div>
                    )}

                    <div className="flex items-center gap-2 pt-1">
                      <button
                        type="button"
                        onClick={() => {
                          if (workspaceTab === 'summary') triggerGenerateSummary(activeWorkspaceDoc.id, true);
                          else if (workspaceTab === 'notes') triggerGenerateNotes(activeWorkspaceDoc.id, true);
                        }}
                        className="px-3 py-1.5 bg-amber-700 hover:bg-amber-800 text-white text-xs font-semibold rounded-lg shadow-[0_1px_2px_rgba(0,0,0,0.03)]"
                      >
                        Retry Generation
                      </button>
                      <Link
                        href="/settings"
                        className="px-3 py-1.5 bg-white border border-amber-300 text-amber-900 text-xs font-semibold rounded-lg hover:bg-amber-50"
                      >
                        View Settings
                      </Link>
                    </div>
                  </div>
                )}

                {/* TAB 1: SUMMARY */}
                {!isGeneratingAI && !aiError && workspaceTab === 'summary' && (
                  summaryData ? (
                    <div className="space-y-6">
                      {/* Main Topic & Overview */}
                      <div className="p-5 bg-blue-50/50 rounded-xl border border-blue-200/80 space-y-2">
                        <div className="flex items-center justify-between text-xs text-blue-800">
                          <span className="font-medium">Main Topic</span>
                          <span className="text-[11px] font-mono text-neutral-500">Model: {summaryData.model_used}</span>
                        </div>
                        <h4 className="text-base font-medium text-neutral-900">{summaryData.main_topic}</h4>
                        <p className="text-xs text-neutral-700 leading-relaxed pt-1 whitespace-pre-line">
                          {summaryData.overview}
                        </p>
                      </div>

                      {/* Important Concepts */}
                      <div className="space-y-2">
                        <h5 className="text-xs font-medium text-neutral-600">
                          Important Concepts
                        </h5>
                        <div className="flex flex-wrap gap-2">
                          {summaryData.important_concepts.map((concept, i) => (
                            <span
                              key={i}
                              className="text-xs font-semibold bg-neutral-100 text-neutral-800 px-3 py-1 rounded-lg border border-neutral-200"
                            >
                              {concept}
                            </span>
                          ))}
                        </div>
                      </div>

                      {/* Key Points with Page Citations */}
                      <div className="space-y-2.5">
                        <h5 className="text-xs font-medium text-neutral-600">
                          Key Points & Grounded Takeaways
                        </h5>
                        <ul className="space-y-2">
                          {summaryData.key_points.map((pt, i) => (
                            <li
                              key={i}
                              className="text-xs text-neutral-800 p-3 bg-neutral-50 rounded-xl border border-neutral-200/80 leading-relaxed flex items-start gap-2"
                            >
                              <span className="w-5 h-5 rounded-full bg-blue-600 text-white text-[10px] font-medium flex items-center justify-center shrink-0 mt-0.5">
                                {i + 1}
                              </span>
                              <span>{pt}</span>
                            </li>
                          ))}
                        </ul>
                      </div>

                      {/* Definitions Table */}
                      {summaryData.important_definitions.length > 0 && (
                        <div className="space-y-2.5">
                          <h5 className="text-xs font-medium text-neutral-600">
                            Core Terminology & Definitions
                          </h5>
                          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                            {summaryData.important_definitions.map((def, i) => (
                              <div
                                key={i}
                                className="p-3.5 bg-white rounded-xl border border-neutral-200 space-y-1 shadow-[0_1px_2px_rgba(0,0,0,0.03)]"
                              >
                                <div className="flex items-center justify-between text-xs">
                                  <span className="font-medium text-blue-700">{def.term}</span>
                                  {def.page_reference && (
                                    <span className="text-[10px] font-mono bg-blue-50 text-blue-600 px-1.5 py-0.2 rounded border border-blue-200">
                                      Page {def.page_reference}
                                    </span>
                                  )}
                                </div>
                                <p className="text-xs text-neutral-600 leading-relaxed">
                                  {def.definition}
                                </p>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Conclusion */}
                      <div className="p-4 bg-neutral-50 rounded-xl border border-neutral-200 space-y-1">
                        <h5 className="text-xs font-medium text-neutral-500">
                          Concise Conclusion
                        </h5>
                        <p className="text-xs text-neutral-800 leading-relaxed font-medium">
                          {summaryData.concise_conclusion}
                        </p>
                      </div>
                    </div>
                  ) : (
                    <div className="py-12 text-center space-y-2">
                      <BookOpen className="w-8 h-8 text-neutral-400 mx-auto" />
                      <p className="text-sm font-semibold text-neutral-700">No summary generated yet</p>
                      <button
                        type="button"
                        onClick={() => triggerGenerateSummary(activeWorkspaceDoc.id)}
                        className="px-4 py-2 bg-blue-600 text-white text-xs font-semibold rounded-lg hover:bg-blue-700"
                      >
                        Generate Summary Now
                      </button>
                    </div>
                  )
                )}

                {/* TAB 2: STUDY NOTES */}
                {!isGeneratingAI && !aiError && workspaceTab === 'notes' && (
                  notesData ? (
                    <div className="space-y-5">
                      <div className="flex items-center justify-between pb-2 border-b border-neutral-200">
                        <div className="text-xs text-neutral-500 font-mono">
                          Model: {notesData.model_used} • Pages cited: {notesData.referenced_pages.join(', ') || 'All'}
                        </div>
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => handleCopyNotes(notesData.formatted_notes_markdown)}
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-blue-50 text-blue-700 hover:bg-blue-100 border border-blue-200 rounded-lg text-xs font-semibold transition-colors"
                          >
                            {copiedNotes ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
                            <span>{copiedNotes ? 'Copied!' : 'Copy Full Study Notes'}</span>
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDownloadNotes(notesData.document_title || 'study_notes', notesData.formatted_notes_markdown)}
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-neutral-100 text-neutral-700 hover:bg-neutral-200 border border-neutral-300 rounded-lg text-xs font-semibold transition-colors"
                          >
                            <Download className="w-3.5 h-3.5" />
                            <span>Download .md</span>
                          </button>
                        </div>
                      </div>

                      {/* Modular Study Sections */}
                      <div className="space-y-4">
                        {notesData.sections.map((section, idx) => (
                          <div
                            key={idx}
                            className="p-5 bg-white rounded-xl border border-neutral-200 space-y-3 shadow-[0_1px_2px_rgba(0,0,0,0.03)]"
                          >
                            <div className="flex items-center justify-between">
                              <h4 className="text-sm font-medium text-neutral-900 flex items-center gap-2">
                                <span className="w-5 h-5 rounded-md bg-blue-100 text-blue-700 text-xs flex items-center justify-center font-medium">
                                  {idx + 1}
                                </span>
                                {section.heading}
                              </h4>
                              {section.page_references.length > 0 && (
                                <span className="text-[10px] font-mono text-neutral-500 bg-neutral-100 px-2 py-0.5 rounded">
                                  Pages: {section.page_references.join(', ')}
                                </span>
                              )}
                            </div>

                            <ul className="space-y-1.5 pl-6 list-disc text-xs text-neutral-700 leading-relaxed">
                              {section.bullet_points.map((bp, bidx) => (
                                <li key={bidx}>{bp}</li>
                              ))}
                            </ul>

                            {section.key_takeaway && (
                              <div className="p-2.5 bg-blue-50/60 rounded-lg border border-blue-200/70 text-xs text-blue-900">
                                <strong>Exam Takeaway:</strong> {section.key_takeaway}
                              </div>
                            )}
                          </div>
                        ))}
                      </div>

                      {/* Raw Markdown Accordion */}
                      <div className="pt-4 border-t border-neutral-200">
                        <details className="text-xs group">
                          <summary className="font-semibold text-neutral-600 cursor-pointer hover:text-blue-600 select-none">
                            View Formatted Markdown Source
                          </summary>
                          <pre className="mt-2 p-4 bg-neutral-900 text-neutral-100 rounded-xl overflow-x-auto text-[11px] font-mono leading-relaxed max-h-72">
                            {notesData.formatted_notes_markdown}
                          </pre>
                        </details>
                      </div>
                    </div>
                  ) : (
                    <div className="py-12 text-center space-y-2">
                      <FileCheck2 className="w-8 h-8 text-neutral-400 mx-auto" />
                      <p className="text-sm font-semibold text-neutral-700">No notes generated yet</p>
                      <button
                        type="button"
                        onClick={() => triggerGenerateNotes(activeWorkspaceDoc.id)}
                        className="px-4 py-2 bg-blue-600 text-white text-xs font-semibold rounded-lg hover:bg-blue-700"
                      >
                        Generate Study Notes Now
                      </button>
                    </div>
                  )
                )}

                {/* TAB 3: EXTRACTED PAGES (FROM PHASE 2) */}
                {workspaceTab === 'pages' && (
                  activeExtractedPages ? (
                    <div className="space-y-4">
                      {activeExtractedPages.pages.map((p) => (
                        <div
                          key={p.page_number}
                          className="p-4 rounded-xl border border-neutral-200 bg-neutral-50/70 space-y-2"
                        >
                          <div className="flex items-center justify-between text-xs font-semibold text-neutral-700 pb-2 border-b border-neutral-200">
                            <span className="flex items-center gap-1.5 text-blue-700">
                              <BookOpen className="w-3.5 h-3.5" /> Page {p.page_number}
                            </span>
                            <div className="text-[11px] text-neutral-500 font-mono">
                              {p.word_count} words • {p.char_count} chars
                            </div>
                          </div>
                          <p className="text-xs text-neutral-800 font-mono whitespace-pre-wrap leading-relaxed max-h-60 overflow-y-auto bg-white p-3 rounded-lg border border-neutral-200">
                            {p.text || '[No selectable text found on this page]'}
                          </p>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="py-8 text-center text-xs text-neutral-500">
                      Page text details available on newly uploaded PDFs.
                    </div>
                  )
                )}
              </div>

              <div className="p-3 sm:p-4 border-t border-neutral-200 bg-neutral-50 flex items-center justify-between">
                <span className="text-[11px] text-neutral-500 font-medium">
                  {workspaceTab === 'summary' && 'Grounded summary synthesized from extracted text'}
                  {workspaceTab === 'notes' && 'Structured notes with page-anchored citations'}
                  {workspaceTab === 'pages' && 'Raw page text extracted via PyMuPDF'}
                </span>
                <button
                  type="button"
                  onClick={() => setActiveWorkspaceDoc(null)}
                  className="px-4 py-2 bg-neutral-200 hover:bg-neutral-300 text-neutral-800 text-xs font-semibold rounded-lg"
                >
                  Close Hub
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Filter and Search Bar */}
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 bg-white p-3 rounded-xl border border-neutral-200 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
          <div className="relative flex-1 max-w-md">
            <Search className="w-4 h-4 text-neutral-400 absolute left-3 top-1/2 -tranneutral-y-1/2" />
            <input
              type="text"
              placeholder="Search by title, subject, or keywords..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full pl-9 pr-3 py-1.5 text-xs bg-neutral-50 border border-neutral-200 rounded-lg focus:outline-none focus:ring-1 focus:ring-blue-500 text-neutral-900"
            />
          </div>

          <div className="flex items-center gap-2 overflow-x-auto pb-1 sm:pb-0">
            <span className="text-xs font-medium text-neutral-500 flex items-center gap-1">
              <Filter className="w-3.5 h-3.5" /> Topic:
            </span>
            <button
              type="button"
              onClick={() => setSelectedTag('all')}
              className={`px-2.5 py-1 text-xs font-medium rounded-lg transition-colors whitespace-nowrap ${
                selectedTag === 'all'
                  ? 'bg-blue-600 text-white'
                  : 'bg-neutral-100 text-neutral-600 hover:bg-neutral-200'
              }`}
            >
              All Topics
            </button>
            {allTags.map((tag) => (
              <button
                key={tag}
                type="button"
                onClick={() => setSelectedTag(tag)}
                className={`px-2.5 py-1 text-xs font-medium rounded-lg transition-colors whitespace-nowrap ${
                  selectedTag === tag
                    ? 'bg-blue-600 text-white'
                    : 'bg-neutral-100 text-neutral-600 hover:bg-neutral-200'
                }`}
              >
                {tag}
              </button>
            ))}
          </div>
        </div>

        {/* Documents Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {filteredDocs.length === 0 ? (
            <div className="col-span-full py-12 text-center bg-white rounded-xl border border-neutral-200 p-8">
              <AlertCircle className="w-8 h-8 text-neutral-400 mx-auto mb-2" />
              <p className="text-sm font-semibold text-neutral-700">No documents found</p>
              <p className="text-xs text-neutral-500 mt-1">
                Try resetting your search query or topic filter.
              </p>
            </div>
          ) : (
            filteredDocs.map((doc) => (
              <div
                key={doc.id}
                className="bg-white rounded-xl border border-neutral-200 shadow-[0_1px_2px_rgba(0,0,0,0.03)] hover:shadow-md hover:border-neutral-300 transition-colors p-5 flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-start justify-between gap-3 mb-3">
                    <div className="w-10 h-10 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center shrink-0">
                      <FileText className="w-5 h-5" />
                    </div>
                    <span className="text-[10px] font-semibold uppercase px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200/60">
                      {doc.status}
                    </span>
                  </div>

                  <h3 className="text-sm font-medium text-neutral-900 line-clamp-2 hover:text-blue-600 transition-colors">
                    {doc.title}
                  </h3>

                  <p className="text-xs text-neutral-500 mt-2 line-clamp-3 leading-relaxed">
                    {doc.summarySnippet}
                  </p>

                  <div className="mt-4 flex flex-wrap gap-1.5">
                    {doc.tags.map((t) => (
                      <span
                        key={t}
                        className="inline-flex items-center gap-1 text-[10px] font-medium text-neutral-600 bg-neutral-100 px-2 py-0.5 rounded-md"
                      >
                        <Tag className="w-2.5 h-2.5 text-neutral-400" />
                        {t}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="mt-5 pt-4 border-t border-neutral-100 space-y-3">
                  <div className="flex items-center justify-between text-[11px] text-neutral-400">
                    <span className="flex items-center gap-1">
                      <Calendar className="w-3 h-3" />
                      {doc.dateAdded}
                    </span>
                    <span>{doc.pageCount ? `${doc.pageCount} pages` : doc.duration}</span>
                  </div>

                  {/* Primary AI Actions */}
                  <div className="grid grid-cols-2 gap-2">
                    <button
                      type="button"
                      onClick={() => handleOpenWorkspace(doc, 'summary')}
                      className="inline-flex items-center justify-center gap-1 py-1.5 px-2 bg-blue-50 hover:bg-blue-100 text-blue-700 text-xs font-semibold rounded-lg transition-colors border border-blue-200/60"
                    >
                      <Sparkles className="w-3.5 h-3.5" />
                      <span>AI Summary</span>
                    </button>

                    <button
                      type="button"
                      onClick={() => handleOpenWorkspace(doc, 'notes')}
                      className="inline-flex items-center justify-center gap-1 py-1.5 px-2 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 text-xs font-semibold rounded-lg transition-colors border border-indigo-200/60"
                    >
                      <FileCheck2 className="w-3.5 h-3.5" />
                      <span>Study Notes</span>
                    </button>
                  </div>

                  {/* Secondary Links: Chat & Quiz */}
                  <div className="grid grid-cols-2 gap-2 pt-1 border-t border-neutral-100">
                    <Link
                      href={`/chat?docId=${doc.id}`}
                      className="inline-flex items-center justify-center gap-1.5 py-1.5 px-2 bg-neutral-50 hover:bg-neutral-100 text-neutral-700 text-[11px] font-medium rounded-lg transition-colors"
                    >
                      <MessageSquare className="w-3 h-3 text-neutral-400" />
                      <span>Chat</span>
                    </Link>

                    <Link
                      href={`/quizzes?docId=${doc.id}`}
                      className="inline-flex items-center justify-center gap-1.5 py-1.5 px-2 bg-neutral-50 hover:bg-neutral-100 text-neutral-700 text-[11px] font-medium rounded-lg transition-colors"
                    >
                      <HelpCircle className="w-3 h-3 text-neutral-400" />
                      <span>Quiz</span>
                    </Link>
                  </div>

                  <div className="flex justify-end pt-1">
                    <button
                      type="button"
                      onClick={() => handleDelete(doc.id)}
                      className="text-[11px] text-neutral-400 hover:text-rose-600 flex items-center gap-1 transition-colors"
                    >
                      <Trash2 className="w-3 h-3" />
                      <span>Remove</span>
                    </button>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </AppShell>
  );
}
