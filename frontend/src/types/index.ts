export interface User {
  id: number;
  username: string;
  is_admin: boolean;
  created_at?: string;
}

export interface Citation {
  index: number;
  doc_id: number;
  filename: string;
  page: number;
  snippet: string;
}

export interface Message {
  id: number;
  conversation_id: number;
  role: "user" | "assistant";
  content: string;
  citations: Citation[] | null;
  status: "streaming" | "done" | "error";
  feedback: number | null;
  error?: string | null;
  created_at: string;
}

export interface Conversation {
  id: number;
  title: string;
  last_message?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail extends Conversation {
  messages: Message[];
}

export type DocumentStatus = "pending" | "processing" | "indexed" | "failed";

export interface DocumentInfo {
  id: number;
  original_name: string;
  file_size: number;
  status: DocumentStatus;
  chunk_count: number;
  total_pages: number;
  progress: number;
  error?: string | null;
  created_at: string;
  updated_at: string;
}

export interface Stats {
  documents_total: number;
  documents_indexed: number;
  documents_processing: number;
  documents_failed: number;
  chunks_total: number;
  vectors_total: number;
  questions_7d: number;
  feedback_like: number;
  feedback_dislike: number;
  embedding_cache_rows: number;
  embedding_cache_hits: number;
  embedding_cache_misses: number;
}

export interface SSEEventHandlers {
  onMeta?: (meta: {
    conversation_id: number;
    user_message_id: number;
    assistant_message_id: number;
  }) => void;
  onDelta?: (text: string) => void;
  onCitations?: (citations: Citation[]) => void;
  onDone?: (data: { message_id: number }) => void;
  onError?: (detail: string) => void;
}
