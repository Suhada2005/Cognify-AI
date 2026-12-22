/**
 * Cognify AI API Service Layer
 * 
 * Integrates with Python FastAPI backend (Phase 2 & Phase 3).
 * Environment Variable: NEXT_PUBLIC_API_URL (defaults to http://127.0.0.1:8000)
 */

import {
  YouTubeTranscriptResponse,
  YouTubeAINotesResponse,
  YouTubeFullProcessResponse,
  QuizItem,
  QuizGenerateRequest,
  QuizAttemptResult,
  FlashcardDeck,
  FlashcardItem,
  FlashcardGenerateRequest,
  SpacedRepetitionSummary,
} from '@/types';

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000';

const ACCESS_TOKEN_KEY = 'cognify_access_token';
const REFRESH_TOKEN_KEY = 'cognify_refresh_token';

export const tokenStorage = {
  getAccessToken(): string | null {
    if (typeof window === 'undefined') return null;
    return localStorage.getItem(ACCESS_TOKEN_KEY);
  },
  getRefreshToken(): string | null {
    if (typeof window === 'undefined') return null;
    return localStorage.getItem(REFRESH_TOKEN_KEY);
  },
  setTokens(access: string, refresh: string): void {
    if (typeof window === 'undefined') return;
    localStorage.setItem(ACCESS_TOKEN_KEY, access);
    localStorage.setItem(REFRESH_TOKEN_KEY, refresh);
  },
  clearTokens(): void {
    if (typeof window === 'undefined') return;
    localStorage.removeItem(ACCESS_TOKEN_KEY);
    localStorage.removeItem(REFRESH_TOKEN_KEY);
  },
};

let refreshPromise: Promise<string | null> | null = null;

async function attemptTokenRefresh(): Promise<string | null> {
  const refreshToken = tokenStorage.getRefreshToken();
  if (!refreshToken) return null;

  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const res = await apiFetch(`${API_BASE_URL}/api/auth/refresh`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ refresh_token: refreshToken }),
        });
        if (!res.ok) {
          tokenStorage.clearTokens();
          if (typeof window !== 'undefined') {
            window.dispatchEvent(new Event('cognify-auth-expired'));
          }
          return null;
        }
        const data = await res.json();
        tokenStorage.setTokens(data.access_token, data.refresh_token);
        return data.access_token as string;
      } catch {
        return null;
      } finally {
        refreshPromise = null;
      }
    })();
  }
  return refreshPromise;
}

export async function apiFetch(url: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers || {});
  const token = tokenStorage.getAccessToken();
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  let res = await fetch(url, { ...init, headers });

  if (res.status === 401 && !url.includes('/api/auth/refresh') && !url.includes('/api/auth/login')) {
    const newToken = await attemptTokenRefresh();
    if (newToken) {
      const retryHeaders = new Headers(init.headers || {});
      retryHeaders.set('Authorization', `Bearer ${newToken}`);
      res = await fetch(url, { ...init, headers: retryHeaders });
    }
  }
  return res;
}

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  avatar_url?: string | null;
  institution?: string | null;
  major?: string | null;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  refresh_token: string;
  user: AuthUser;
}

export interface BackendDocumentListItem {
  id: string;
  original_filename: string;
  stored_filename: string;
  file_size_bytes: number;
  page_count: number;
  total_words: number;
  total_characters: number;
  is_scanned: boolean;
  created_at?: string | null;
}

export class ApiError extends Error {
  status?: number;
  data?: AIServiceErrorDetail | string | null;

  constructor(message: string, status?: number, data?: AIServiceErrorDetail | string | null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.data = data;
  }
}

function handleNetworkError(err: unknown): never {
  if (
    err instanceof TypeError ||
    (err instanceof Error && (err.message.includes('fetch') || err.message.includes('Failed to fetch')))
  ) {
    throw new Error(
      `Cannot connect to Cognify backend at ${API_BASE_URL}. Ensure the Python FastAPI server is running on port 8000.`
    );
  }
  throw err;
}

export interface SavedYouTubeNoteItem {
  id: string;
  video_id: string;
  video_url: string;
  title: string;
  duration_seconds: number;
  transcript: YouTubeTranscriptResponse;
  ai_notes?: YouTubeAINotesResponse | null;
  created_at?: string | null;
}

export interface AIChatCitation {
  document_title: string;
  page_reference: string;
  excerpt: string;
}

export interface AIChatResponse {
  answer: string;
  citations: AIChatCitation[];
  model_used: string;
  generated_at: string;
}

export interface HealthCheckResponse {
  status: 'ok' | 'degraded';
  version: string;
  database: boolean;
  database_engine?: string;
  modelService: boolean;
  pymupdf_installed?: boolean;
  upload_limit_mb?: number | null;
}

export interface BackendExtractedPage {
  page_number: number;
  text: string;
  char_count: number;
  word_count: number;
  has_images: boolean;
}

export interface BackendDocumentResponse {
  id: string;
  original_filename: string;
  stored_filename: string;
  file_size_bytes: number;
  file_size_formatted: string;
  page_count: number;
  total_characters: number;
  total_words: number;
  is_scanned: boolean;
  ocr_recommended: boolean;
  ocr_note?: string | null;
  ocr_status?: 'pending' | 'processing' | 'completed' | 'failed' | null;
  ocr_pages_done?: number;
  ocr_pages_total?: number;
  ocr_error?: string | null;
  metadata: {
    title?: string | null;
    author?: string | null;
    subject?: string | null;
    creator?: string | null;
    producer?: string | null;
    creation_date?: string | null;
  };
  pages: BackendExtractedPage[];
  uploaded_at: string;
}

export interface AIProviderInfo {
  id: string;
  label: string;
  model: string;
  is_configured: boolean;
}

export interface AIStatusResponse {
  provider: string;
  model: string;
  is_configured: boolean;
  message: string;
  providers?: AIProviderInfo[];
}

export interface DefinitionItem {
  term: string;
  definition: string;
  page_reference?: number | null;
}

export interface DocumentSummaryResponse {
  document_id: string;
  document_title: string;
  main_topic: string;
  overview: string;
  important_concepts: string[];
  key_points: string[];
  important_definitions: DefinitionItem[];
  concise_conclusion: string;
  referenced_pages: number[];
  model_used: string;
  generated_at: string;
}

export interface StudyNoteSection {
  heading: string;
  bullet_points: string[];
  page_references: number[];
  key_takeaway?: string | null;
}

export interface StudyNotesResponse {
  document_id: string;
  document_title: string;
  sections: StudyNoteSection[];
  formatted_notes_markdown: string;
  referenced_pages: number[];
  model_used: string;
  generated_at: string;
}

export interface AIServiceErrorDetail {
  error?: string;
  message: string;
  provider?: string;
  env_variable?: string;
  setup_guide?: string;
}

export const cognifyApi = {
  /**
   * Health check endpoint
   */
  async checkHealth(): Promise<HealthCheckResponse> {
    try {
      const res = await fetch(`${API_BASE_URL}/health`);
      if (!res.ok) throw new Error(`Health check returned status ${res.status}`);
      const data = await res.json();
      return {
        status: data.status || 'ok',
        version: data.version || '0.3.0-phase3',
        database: data.database ?? true,
        database_engine: data.database_engine || 'postgresql',
        modelService: Boolean(data.pymupdf_installed),
        pymupdf_installed: data.pymupdf_installed,
        upload_limit_mb: data.upload_limit_mb ?? null,
      };
    } catch {
      return {
        status: 'degraded',
        version: '0.3.0-offline',
        database: false,
        modelService: false,
      };
    }
  },

  /**
   * Check LLM provider configuration status without exposing secrets
   */
  async getAIStatus(): Promise<AIStatusResponse> {
    try {
      const res = await apiFetch(`${API_BASE_URL}/api/ai/status`);
      if (!res.ok) throw new Error(`AI status check failed with HTTP ${res.status}`);
      return await res.json();
    } catch {
      return {
        provider: 'gemini',
        model: 'gemini-3.5-flash-lite',
        is_configured: false,
        message: 'Backend AI status endpoint unreachable.',
      };
    }
  },

  /**
   * Switch the active AI provider on the backend ('gemini' | 'openai')
   */
  async setAIProvider(provider: 'gemini' | 'openai'): Promise<AIStatusResponse> {
    const res = await apiFetch(`${API_BASE_URL}/api/ai/provider`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ provider }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `Failed to switch AI provider (${res.status})`);
    }
    return res.json();
  },

  /**
   * Upload and process a PDF through FastAPI + PyMuPDF (Stage 1: returns immediately; OCR runs in background)
   */
  async uploadDocument(file: File): Promise<BackendDocumentResponse> {
    const formData = new FormData();
    formData.append('file', file);

    try {
      const res = await apiFetch(`${API_BASE_URL}/api/documents`, {
        method: 'POST',
        body: formData,
      });

      if (!res.ok) {
        let errorDetail = `Document upload failed with HTTP ${res.status}`;
        try {
          const errorJson = await res.json();
          if (errorJson.detail) {
            errorDetail = typeof errorJson.detail === 'string'
              ? errorJson.detail
              : JSON.stringify(errorJson.detail);
          }
        } catch {
          // Fallback
        }
        throw new Error(errorDetail);
      }

      return await res.json();
    } catch (err: unknown) {
      handleNetworkError(err);
    }
  },

  /**
   * Generate or retrieve document summary
   */
  async generateDocumentSummary(
    documentId: string,
    forceRefresh: boolean = false,
  ): Promise<DocumentSummaryResponse> {
    const url = `${API_BASE_URL}/api/documents/${documentId}/summary${forceRefresh ? '?force_refresh=true' : ''}`;
    const res = await apiFetch(url, { method: 'POST' });

    if (!res.ok) {
      let errorData: { detail?: AIServiceErrorDetail | string } | null = null;
      try {
        errorData = (await res.json()) as { detail?: AIServiceErrorDetail | string };
      } catch {
        // Non-JSON error
      }
      const detail = errorData?.detail || `AI Summary request failed with HTTP ${res.status}`;
      const msg = typeof detail === 'string' ? detail : detail.message || JSON.stringify(detail);
      throw new ApiError(msg, res.status, errorData?.detail ?? null);
    }

    return res.json();
  },

  /**
   * Generate or retrieve detailed structured study notes
   */
  async generateStudyNotes(
    documentId: string,
    forceRefresh: boolean = false,
  ): Promise<StudyNotesResponse> {
    const url = `${API_BASE_URL}/api/documents/${documentId}/notes${forceRefresh ? '?force_refresh=true' : ''}`;
    const res = await apiFetch(url, { method: 'POST' });

    if (!res.ok) {
      let errorData: { detail?: AIServiceErrorDetail | string } | null = null;
      try {
        errorData = (await res.json()) as { detail?: AIServiceErrorDetail | string };
      } catch {
        // Non-JSON error
      }
      const detail = errorData?.detail || `AI Notes request failed with HTTP ${res.status}`;
      const msg = typeof detail === 'string' ? detail : detail.message || JSON.stringify(detail);
      throw new ApiError(msg, res.status, errorData?.detail ?? null);
    }

    return res.json();
  },

  /**
   * Fetch captions and transcript for a YouTube video
   */
  async fetchYouTubeTranscript(url: string): Promise<YouTubeTranscriptResponse> {
    const res = await apiFetch(`${API_BASE_URL}/api/youtube/transcript`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url }),
    });

    if (!res.ok) {
      let errorDetail = `YouTube transcript request failed with HTTP ${res.status}`;
      try {
        const errorJson = await res.json();
        if (errorJson.detail) {
          errorDetail = typeof errorJson.detail === 'string'
            ? errorJson.detail
            : JSON.stringify(errorJson.detail);
        }
      } catch {
        // Fallback
      }
      throw new ApiError(errorDetail, res.status);
    }

    return res.json();
  },

  /**
   * Process YouTube video: fetch transcript and generate AI study notes
   */
  async processYouTubeVideo(
    url: string,
    generateAiNotes: boolean = true,
  ): Promise<YouTubeFullProcessResponse> {
    const res = await apiFetch(`${API_BASE_URL}/api/youtube/process`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url, generate_ai_notes: generateAiNotes }),
    });

    if (!res.ok) {
      let errorDetail = `YouTube processing failed with HTTP ${res.status}`;
      try {
        const errorJson = await res.json();
        if (errorJson.detail) {
          errorDetail = typeof errorJson.detail === 'string'
            ? errorJson.detail
            : JSON.stringify(errorJson.detail);
        }
      } catch {
        // Fallback
      }
      throw new ApiError(errorDetail, res.status);
    }

    return res.json();
  },

  /**
   * Phase 5: List practice quizzes
   */
  async getQuizzes(): Promise<QuizItem[]> {
    try {
      const res = await apiFetch(`${API_BASE_URL}/api/quizzes`);
      if (!res.ok) throw new Error(`Failed to fetch quizzes: HTTP ${res.status}`);
      return await res.json();
    } catch {
      return [];
    }
  },

  /**
   * Phase 5: Get quiz by ID
   */
  async getQuiz(quizId: string): Promise<QuizItem> {
    try {
      const res = await apiFetch(`${API_BASE_URL}/api/quizzes/${quizId}`);
      if (!res.ok) throw new Error(`Quiz ${quizId} not found`);
      return await res.json();
    } catch (err: unknown) {
      handleNetworkError(err);
    }
  },

  /**
   * Phase 5: Generate quiz from PDF or YouTube
   */
  async generateQuiz(req: QuizGenerateRequest): Promise<QuizItem> {
    try {
      const res = await apiFetch(`${API_BASE_URL}/api/quizzes/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(req),
      });
      if (!res.ok) {
        let detail = `Quiz generation failed with HTTP ${res.status}`;
        try {
          const errJson = await res.json();
          if (errJson.detail) detail = errJson.detail;
        } catch {}
        throw new Error(detail);
      }
      return await res.json();
    } catch (err: unknown) {
      handleNetworkError(err);
    }
  },

  /**
   * Phase 5: Submit quiz answers and receive score and review
   */
  async submitQuizAttempt(
    quizId: string,
    selectedAnswers: Record<number, number>,
  ): Promise<QuizAttemptResult> {
    try {
      const res = await apiFetch(`${API_BASE_URL}/api/quizzes/${quizId}/submit`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ selected_answers: selectedAnswers }),
      });
      if (!res.ok) {
        let detail = `Quiz submission failed with HTTP ${res.status}`;
        try {
          const errJson = await res.json();
          if (errJson.detail) detail = errJson.detail;
        } catch {}
        throw new Error(detail);
      }
      return await res.json();
    } catch (err: unknown) {
      handleNetworkError(err);
    }
  },

  /**
   * Phase 5: Get quiz attempts history
   */
  async getQuizAttempts(): Promise<QuizAttemptResult[]> {
    try {
      const res = await apiFetch(`${API_BASE_URL}/api/quizzes/attempts/history`);
      if (!res.ok) return [];
      return await res.json();
    } catch {
      return [];
    }
  },

  /**
   * Phase 5: List flashcard decks
   */
  async getFlashcardDecks(): Promise<FlashcardDeck[]> {
    try {
      const res = await apiFetch(`${API_BASE_URL}/api/flashcards/decks`);
      if (!res.ok) return [];
      return await res.json();
    } catch {
      return [];
    }
  },

  /**
   * Phase 5: Get flashcard deck by ID
   */
  async getFlashcardDeck(deckId: string): Promise<FlashcardDeck> {
    try {
      const res = await apiFetch(`${API_BASE_URL}/api/flashcards/decks/${deckId}`);
      if (!res.ok) throw new Error(`Deck ${deckId} not found`);
      return await res.json();
    } catch (err: unknown) {
      handleNetworkError(err);
    }
  },

  /**
   * Phase 5: Generate flashcard deck from PDF or YouTube
   */
  async generateFlashcardDeck(req: FlashcardGenerateRequest): Promise<FlashcardDeck> {
    try {
      const res = await apiFetch(`${API_BASE_URL}/api/flashcards/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(req),
      });
      if (!res.ok) {
        let detail = `Flashcard generation failed with HTTP ${res.status}`;
        try {
          const errJson = await res.json();
          if (errJson.detail) detail = errJson.detail;
        } catch {}
        throw new Error(detail);
      }
      return await res.json();
    } catch (err: unknown) {
      handleNetworkError(err);
    }
  },

  /**
   * Phase 5: Review flashcard with SM-2 spaced repetition rating
   */
  async reviewFlashcard(cardId: string, rating: number): Promise<FlashcardItem> {
    try {
      const res = await apiFetch(`${API_BASE_URL}/api/flashcards/review`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ card_id: cardId, rating }),
      });
      if (!res.ok) throw new Error(`Card review failed with HTTP ${res.status}`);
      return await res.json();
    } catch (err: unknown) {
      handleNetworkError(err);
    }
  },

  /**
   * Phase 5: Get flashcards due for review
   */
  async getDueFlashcards(): Promise<FlashcardItem[]> {
    try {
      const res = await apiFetch(`${API_BASE_URL}/api/flashcards/due`);
      if (!res.ok) return [];
      return await res.json();
    } catch {
      return [];
    }
  },

  /**
   * Phase 5: Get retention and spaced repetition summary metrics
   */
  async getRetentionSummary(): Promise<SpacedRepetitionSummary | null> {
    try {
      const res = await apiFetch(`${API_BASE_URL}/api/quizzes/summary/metrics`);
      if (!res.ok) return null;
      return await res.json();
    } catch {
      return null;
    }
  },

  /**
   * Authentication: Register
   */
  async register(payload: {
    email: string;
    password: string;
    full_name: string;
    institution?: string;
    major?: string;
  }): Promise<TokenResponse> {
    const res = await fetch(`${API_BASE_URL}/api/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `Registration failed (${res.status})`);
    }
    return res.json();
  },

  /**
   * Authentication: Login
   */
  async login(payload: { email: string; password: string }): Promise<TokenResponse> {
    const res = await fetch(`${API_BASE_URL}/api/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `Login failed (${res.status})`);
    }
    return res.json();
  },

  /**
   * Authentication: Google OAuth Public Config
   */
  async getGoogleConfig(): Promise<{ enabled: boolean; client_id: string | null }> {
    try {
      const res = await fetch(`${API_BASE_URL}/api/auth/google/config`);
      if (!res.ok) return { enabled: false, client_id: null };
      return await res.json();
    } catch {
      return { enabled: false, client_id: null };
    }
  },

  /**
   * Authentication: Google OAuth ID Token Exchange
   */
  async googleLogin(idToken: string): Promise<TokenResponse> {
    const res = await fetch(`${API_BASE_URL}/api/auth/google`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id_token: idToken }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `Google sign-in failed (${res.status})`);
    }
    return res.json();
  },

  /**
   * Authentication: Get Current User Profile
   */
  async getMe(): Promise<AuthUser> {
    const res = await apiFetch(`${API_BASE_URL}/api/auth/me`);
    if (!res.ok) {
      throw new Error('Failed to fetch user profile.');
    }
    return res.json();
  },

  /**
   * Authentication: Update Current User Profile
   */
  async updateMe(payload: {
    full_name?: string;
    institution?: string;
    major?: string;
  }): Promise<AuthUser> {
    const res = await apiFetch(`${API_BASE_URL}/api/auth/me`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Failed to update profile.');
    }
    return res.json();
  },

  /**
   * Authentication: Logout & Revoke Refresh Token
   */
  async logout(): Promise<void> {
    const refreshToken = tokenStorage.getRefreshToken();
    try {
      if (tokenStorage.getAccessToken()) {
        await apiFetch(`${API_BASE_URL}/api/auth/logout`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ refresh_token: refreshToken || '' }),
        });
      }
    } catch {
      // Clear local session regardless of network error
    } finally {
      tokenStorage.clearTokens();
    }
  },

  /**
   * Documents: List User or Guest Documents
   */
  async listDocuments(): Promise<BackendDocumentListItem[]> {
    try {
      const res = await apiFetch(`${API_BASE_URL}/api/documents`);
      if (!res.ok) return [];
      return await res.json();
    } catch {
      return [];
    }
  },

  /**
   * Documents: Get Full Document Details & Extracted Pages
   */
  async getDocument(documentId: string): Promise<BackendDocumentResponse> {
    const res = await apiFetch(`${API_BASE_URL}/api/documents/${documentId}`);
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `Failed to load document (${res.status})`);
    }
    return res.json();
  },

  /**
   * Documents: Delete Document
   */
  async deleteDocument(documentId: string): Promise<void> {
    const res = await apiFetch(`${API_BASE_URL}/api/documents/${documentId}`, {
      method: 'DELETE',
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `Failed to delete document (${res.status})`);
    }
  },

  /**
   * YouTube: List Saved Notes
   */
  async listYouTubeNotes(): Promise<SavedYouTubeNoteItem[]> {
    try {
      const res = await apiFetch(`${API_BASE_URL}/api/youtube/notes`);
      if (!res.ok) return [];
      return await res.json();
    } catch {
      return [];
    }
  },

  /**
   * YouTube: Delete Saved Note
   */
  async deleteYouTubeNote(noteId: string): Promise<void> {
    const res = await apiFetch(`${API_BASE_URL}/api/youtube/notes/${noteId}`, {
      method: 'DELETE',
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `Failed to delete YouTube note (${res.status})`);
    }
  },

  /**
   * AI Study Chat: Grounded Document Q&A
   */
  async chatWithDocument(
    documentId: string,
    message: string,
    history: Array<{ role: 'user' | 'assistant'; content: string }> = []
  ): Promise<AIChatResponse> {
    const res = await apiFetch(`${API_BASE_URL}/api/ai/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ document_id: documentId, message, history }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      if (res.status === 503 && err.detail && typeof err.detail === 'object') {
        throw { isAIConfigError: true, ...err.detail };
      }
      throw new Error(
        typeof err.detail === 'string'
          ? err.detail
          : `AI chat failed (${res.status})`
      );
    }
    return res.json();
  },
};

