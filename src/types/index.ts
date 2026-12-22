export type DocumentType = 'pdf' | 'youtube' | 'notes';

export interface DocumentItem {
  id: string;
  title: string;
  type: DocumentType;
  fileSize?: string;
  pageCount?: number;
  duration?: string;
  dateAdded: string;
  status: 'ready' | 'processing' | 'failed';
  tags: string[];
  summarySnippet: string;
  keyTopics: string[];
}

export interface QuickAction {
  id: string;
  title: string;
  description: string;
  href: string;
  iconName: 'Upload' | 'Youtube' | 'Bot' | 'BookOpen';
  badge?: string;
  accentColor: string;
}

export interface MetricCardData {
  id: string;
  label: string;
  value: string;
  change: string;
  changeType: 'positive' | 'neutral' | 'negative';
  period: string;
  iconName: 'Clock' | 'FileText' | 'Award' | 'TrendingUp';
}

export interface RevisionTaskItem {
  id: string;
  title: string;
  subject: string;
  dueDate: string;
  priority: 'high' | 'medium' | 'low';
  completed: boolean;
  estimatedMinutes: number;
}

export interface QuizQuestion {
  id: string;
  question: string;
  options: string[];
  correctIndex?: number;
  correct_index?: number;
  explanation: string;
  citation?: string;
}

export interface QuizItem {
  id: string;
  title: string;
  documentTitle?: string;
  source_title?: string;
  source_type?: 'pdf' | 'youtube' | 'custom';
  source_id?: string;
  questionCount?: number;
  question_count?: number;
  difficulty: 'Easy' | 'Medium' | 'Hard';
  bestScore?: number;
  best_score?: number;
  lastAttemptDate?: string;
  last_attempt_date?: string;
  questions: QuizQuestion[];
  created_at?: string;
}

export interface QuizGenerateRequest {
  source_type: 'pdf' | 'youtube';
  document_id?: string;
  video_url?: string;
  question_count?: number;
  difficulty?: 'Easy' | 'Medium' | 'Hard';
}

export interface QuestionReview {
  question_idx: number;
  question: string;
  options: string[];
  selected_option?: number | null;
  correct_option: number;
  is_correct: boolean;
  explanation: string;
  citation?: string | null;
}

export interface QuizAttemptResult {
  attempt_id: string;
  quiz_id: string;
  quiz_title: string;
  source_title: string;
  total_questions: number;
  correct_count: number;
  score_percentage: number;
  passed: boolean;
  completed_at: string;
  review: QuestionReview[];
}

export interface FlashcardItem {
  id: string;
  deck_id?: string;
  front: string;
  back: string;
  category: string;
  repetition_count?: number;
  ease_factor?: number;
  interval_days?: number;
  masteryLevel?: 'new' | 'learning' | 'mastered';
  mastery_level?: 'new' | 'learning' | 'mastered';
  last_reviewed_at?: string | null;
  next_review_at?: string;
}

export interface FlashcardDeck {
  id: string;
  title: string;
  documentTitle?: string;
  source_title?: string;
  source_type?: 'pdf' | 'youtube';
  source_id?: string;
  cardCount?: number;
  card_count?: number;
  cards: FlashcardItem[];
  created_at?: string;
}

export interface FlashcardGenerateRequest {
  source_type: 'pdf' | 'youtube';
  document_id?: string;
  video_url?: string;
  card_count?: number;
}

export interface SpacedRepetitionSummary {
  total_cards: number;
  due_today_count: number;
  new_count: number;
  learning_count: number;
  mastered_count: number;
  total_quizzes: number;
  total_attempts: number;
  average_quiz_score: number;
  recent_attempts: QuizAttemptResult[];
}

export interface ChatMessage {
  id: string;
  sender: 'user' | 'ai';
  text: string;
  timestamp: string;
  citations?: {
    documentTitle: string;
    pageOrTimestamp: string;
    excerpt: string;
  }[];
}

export interface YouTubeVideoSummary {
  id: string;
  title: string;
  channelName: string;
  videoUrl: string;
  duration: string;
  publishedDate: string;
  summary: string;
  keyTakeaways: string[];
  timestamps: {
    time: string;
    label: string;
  }[];
}

// Phase 4: Full YouTube Transcript & AI Notes Types
export interface TranscriptSnippet {
  text: string;
  start: number;
  duration: number;
  timestamp_formatted: string;
}

export interface YouTubeProcessRequest {
  url: string;
  generate_ai_notes?: boolean;
}

export interface YouTubeTranscriptResponse {
  video_id: string;
  video_url: string;
  total_snippets: number;
  total_words: number;
  total_duration_seconds: number;
  duration_formatted: string;
  snippets: TranscriptSnippet[];
  full_transcript_text: string;
  fetched_at: string;
}

export interface VideoChapter {
  timestamp: string;
  title: string;
}

export interface VideoDefinition {
  term: string;
  definition: string;
  timestamp?: string | null;
}

export interface YouTubeAINotesResponse {
  video_id: string;
  video_url: string;
  concise_summary: string;
  key_concepts: string[];
  important_definitions: VideoDefinition[];
  important_takeaways: string[];
  structured_notes_markdown: string;
  timestamped_chapters: VideoChapter[];
  model_used: string;
  generated_at: string;
}

export interface YouTubeFullProcessResponse {
  transcript: YouTubeTranscriptResponse;
  ai_notes?: YouTubeAINotesResponse | null;
  ai_status_message?: string | null;
}


export interface UserProfile {
  name: string;
  email: string;
  avatarUrl?: string;
  institution: string;
  major: string;
  targetDailyMinutes: number;
  defaultDifficulty: 'Easy' | 'Medium' | 'Hard';
  emailNotifications: boolean;
  spacedRepetitionAlerts: boolean;
}
