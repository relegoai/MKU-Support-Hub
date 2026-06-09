export type PdfAttachment = {
  filename: string;
  display_name: string;
  token_count: number | null;
  snippet: string | null;
  uploaded_at: string;
};

export type ChatMessage = {
  id: string;
  role: 'assistant' | 'user' | 'system';
  content: string;
  escalated?: boolean;
  image?: string | null;
  pdf_attachment?: PdfAttachment | null;
};

export type ChatResponse = {
  session_id: string;
  response: string;
  escalated: boolean;
  output_format?: 'markdown' | 'pdf' | 'doc';
  file_name?: string | null;
  file_mime?: string | null;
  file_base64?: string | null;
};

export type PdfUploadResponse = {
  session_id: string;
  upload_id?: number;
  status?: 'processing' | 'completed' | 'failed';
  filename: string;
  original_filename?: string;
  file_size_bytes?: number;
  content_hash?: string;
  extracted_text_snippet?: string;
  chunk_count?: number;
  token_count?: number;
};

export type StoredChatSession = {
  sessionId: string;
  studentId: string;
  updatedAt: string;
  messages: ChatMessage[];
};

export type RecentChatSummary = {
  sessionId: string;
  title: string;
  preview: string;
  updatedAt: string;
  messageCount: number;
};

export const quickPrompts = [
  'How do I register for exams?',
  'I need help with my VLMS login.',
  'Where do I check my exam card?',
  'Can you explain the special exams process?',
];

export const chatArchiveStorageKey = 'mku_chat_archive_v1';
export const currentSessionStorageKey = 'mku_session_id';
export const maxRecentChats = 8;

export const welcomeMessage: ChatMessage = {
  id: 'welcome',
  role: 'assistant',
  content: 'Welcome to the MKU Support Hub! 👋 How can I assist you today?',
};
