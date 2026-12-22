'use client';

import React, { useState, useEffect, useRef } from 'react';
import { useRouter } from 'next/navigation';
import { AppShell } from '@/components/layout/AppShell';
import { PageHeader } from '@/components/common/PageHeader';
import { EmptyState } from '@/components/common/EmptyState';
import { cognifyApi } from '@/lib/api';
import { useAuth } from '@/context/AuthContext';
import { ChatMessage, DocumentItem } from '@/types';
import {
  Send,
  Bookmark,
  Bot,
  User,
  Loader2,
  AlertTriangle,
  FileText,
} from 'lucide-react';

export default function AIStudyChatPage() {
  const router = useRouter();
  const { isAuthenticated } = useAuth();
  const [availableDocs, setAvailableDocs] = useState<DocumentItem[]>([]);
  const [selectedDocId, setSelectedDocId] = useState<string>('');
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: 'welcome-msg',
      sender: 'ai',
      text: 'Select one of your uploaded PDFs above and ask a question. Answers are grounded strictly in the extracted document text with page citations.',
      timestamp: 'Ready',
    },
  ]);
  const [inputText, setInputText] = useState('');
  const [isSending, setIsSending] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const msgCounterRef = useRef(1);

  useEffect(() => {
    async function loadDocs() {
      const backendDocs = await cognifyApi.listDocuments();
      const mapped: DocumentItem[] = backendDocs.map((d) => ({
        id: d.id,
        title: d.original_filename.replace(/\.[^/.]+$/, ''),
        type: 'pdf',
        fileSize: `${(d.file_size_bytes / 1024).toFixed(1)} KB`,
        pageCount: d.page_count,
        dateAdded: d.created_at ? new Date(d.created_at).toLocaleDateString() : 'Uploaded',
        summarySnippet: `${d.total_words.toLocaleString()} words extracted across ${d.page_count} pages.`,
        tags: ['Uploaded PDF'],
        keyTopics: [`${d.page_count} Pages`, `${d.total_words} Words`],
        status: 'ready',
      }));

      setAvailableDocs(mapped);
      if (mapped.length > 0) {
        setSelectedDocId(mapped[0].id);
      } else {
        setSelectedDocId('');
      }
    }
    loadDocs();
  }, [isAuthenticated]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isSending]);

  const selectedDoc =
    availableDocs.find((d) => d.id === selectedDocId) || availableDocs[0];

  const suggestedPrompts = [
    'Summarize the main thesis and key mechanisms',
    'List the most important definitions and terms',
    'Create 3 practice exam questions from this material',
    'Explain the core conclusions with page references',
  ];

  const handleSendMessage = async (textToSend?: string) => {
    const text = (textToSend || inputText).trim();
    if (!text || isSending || !selectedDoc) return;

    setChatError(null);
    const userMessage: ChatMessage = {
      id: `msg-${msgCounterRef.current++}`,
      sender: 'user',
      text,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };

    const nextMessages = [...messages, userMessage];
    setMessages(nextMessages);
    if (!textToSend) setInputText('');
    setIsSending(true);

    try {
      const historyPayload = nextMessages
        .filter((m) => m.id !== 'welcome-msg')
        .slice(-6)
        .map((m) => ({
          role: m.sender === 'user' ? ('user' as const) : ('assistant' as const),
          content: m.text,
        }));

      const res = await cognifyApi.chatWithDocument(selectedDoc.id, text, historyPayload);

      const aiReply: ChatMessage = {
        id: `msg-${msgCounterRef.current++}`,
        sender: 'ai',
        text: res.answer,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        citations: res.citations.map((c) => ({
          documentTitle: c.document_title || selectedDoc.title,
          pageOrTimestamp: c.page_reference || 'Document',
          excerpt: c.excerpt,
        })),
      };
      setMessages((prev) => [...prev, aiReply]);
    } catch (err: unknown) {
      const aiErr = err as { data?: { message?: string; setup_guide?: string } };
      if (aiErr?.data && typeof aiErr.data === 'object') {
        const aiCfgErr = aiErr.data;
        setChatError(
          `${aiCfgErr.message || 'AI key not configured.'} (${aiCfgErr.setup_guide || 'Configure your API key in backend/.env'})`
        );
      } else {
        setChatError(err instanceof Error ? err.message : 'Failed to get response from study chat.');
      }
    } finally {
      setIsSending(false);
    }
  };

  return (
    <AppShell>
      <div className="h-[calc(100vh-8.5rem)] flex flex-col space-y-6">
        <PageHeader
          title="Study chat"
          description="Ask questions grounded in your uploaded documents with page citations"
          actions={
            availableDocs.length > 0 ? (
              <div className="flex items-center gap-2.5">
                <label htmlFor="chat-doc-select" className="text-xs font-medium text-neutral-500 whitespace-nowrap">
                  Document
                </label>
                <select
                  id="chat-doc-select"
                  value={selectedDocId}
                  onChange={(e) => setSelectedDocId(e.target.value)}
                  className="text-xs font-medium bg-white text-neutral-900 border border-neutral-300 rounded-lg pl-3 pr-8 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-600 max-w-xs truncate"
                >
                  {availableDocs.map((doc) => (
                    <option key={doc.id} value={doc.id}>
                      {doc.title}
                    </option>
                  ))}
                </select>
              </div>
            ) : undefined
          }
        />

        {availableDocs.length === 0 ? (
          <EmptyState
            icon={FileText}
            title="No documents available for chat"
            description="Upload a PDF document first so the study assistant can answer questions grounded in your course material."
            actionLabel="Go to documents"
            onAction={() => router.push('/documents')}
          />
        ) : (
          <div className="flex-1 bg-white border border-neutral-200/80 rounded-xl shadow-[0_1px_2px_rgba(0,0,0,0.03)] flex flex-col overflow-hidden">
            <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-5">
              {messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex gap-3 ${msg.sender === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  {msg.sender === 'ai' && (
                    <div className="w-8 h-8 rounded-lg bg-neutral-100 text-neutral-700 flex items-center justify-center shrink-0 mt-0.5">
                      <Bot className="w-4 h-4" strokeWidth={1.5} />
                    </div>
                  )}

                  <div
                    className={`max-w-2xl rounded-xl px-4 py-3 text-sm leading-relaxed ${
                      msg.sender === 'user'
                        ? 'bg-neutral-900 text-white'
                        : 'bg-neutral-50 border border-neutral-200/80 text-neutral-800'
                    }`}
                  >
                    <p className="whitespace-pre-wrap">{msg.text}</p>

                    {msg.citations && msg.citations.length > 0 && (
                      <div className="mt-3 pt-2.5 border-t border-neutral-200/80 space-y-1.5">
                        <p className="text-xs font-medium text-neutral-500 flex items-center gap-1.5">
                          <Bookmark className="w-3.5 h-3.5 text-blue-600" strokeWidth={1.5} />
                          <span>Source citations</span>
                        </p>
                        {msg.citations.map((cit, idx) => (
                          <div
                            key={idx}
                            className="text-xs bg-white border border-neutral-200/80 rounded-lg p-2.5 text-neutral-700"
                          >
                            <span className="font-mono font-medium text-blue-600">
                              [{cit.pageOrTimestamp}]
                            </span>{' '}
                            {cit.excerpt}
                          </div>
                        ))}
                      </div>
                    )}

                    <div
                      className={`mt-1.5 text-[11px] font-mono ${
                        msg.sender === 'user' ? 'text-neutral-400 text-right' : 'text-neutral-400'
                      }`}
                    >
                      {msg.timestamp}
                    </div>
                  </div>

                  {msg.sender === 'user' && (
                    <div className="w-8 h-8 rounded-lg bg-neutral-200 text-neutral-700 flex items-center justify-center shrink-0 mt-0.5">
                      <User className="w-4 h-4" strokeWidth={1.5} />
                    </div>
                  )}
                </div>
              ))}

              {isSending && (
                <div className="flex gap-3 justify-start">
                  <div className="w-8 h-8 rounded-lg bg-neutral-100 text-neutral-700 flex items-center justify-center shrink-0">
                    <Bot className="w-4 h-4" strokeWidth={1.5} />
                  </div>
                  <div className="bg-neutral-50 border border-neutral-200/80 rounded-xl px-4 py-3 text-sm text-neutral-600 flex items-center gap-2">
                    <Loader2 className="w-4 h-4 animate-spin text-blue-600" strokeWidth={1.5} />
                    <span>Analyzing {selectedDoc?.title}</span>
                  </div>
                </div>
              )}

              {chatError && (
                <div className="flex items-start gap-2.5 p-3.5 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900">
                  <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" strokeWidth={1.5} />
                  <span>{chatError}</span>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>

            <div className="border-t border-neutral-200/80 bg-neutral-50/70 p-3 sm:p-4 space-y-3">
              <div className="flex gap-2 overflow-x-auto pb-1">
                {suggestedPrompts.map((prompt, i) => (
                  <button
                    key={i}
                    type="button"
                    onClick={() => handleSendMessage(prompt)}
                    disabled={isSending}
                    className="text-xs font-medium text-neutral-700 bg-white hover:bg-neutral-100 border border-neutral-200 rounded-lg px-3 py-1.5 whitespace-nowrap transition-colors duration-150 disabled:opacity-50 focus-ring"
                  >
                    {prompt}
                  </button>
                ))}
              </div>

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  handleSendMessage();
                }}
                className="flex items-center gap-2"
              >
                <input
                  type="text"
                  value={inputText}
                  onChange={(e) => setInputText(e.target.value)}
                  placeholder={`Ask about ${selectedDoc?.title || 'your document'}`}
                  disabled={isSending}
                  className="flex-1 bg-white border border-neutral-300 rounded-lg px-3.5 py-2 text-sm text-neutral-900 placeholder:text-neutral-400 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-600 disabled:opacity-60"
                />
                <button
                  type="submit"
                  disabled={isSending || !inputText.trim()}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-neutral-900 hover:bg-neutral-800 text-white text-sm font-medium transition-colors duration-150 disabled:opacity-50 disabled:cursor-not-allowed focus-ring"
                >
                  <Send className="w-4 h-4" strokeWidth={1.5} />
                  <span className="hidden sm:inline">Send</span>
                </button>
              </form>
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
