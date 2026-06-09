'use client';

import { useEffect, useMemo, useState } from 'react';
import {
  ChatMessage,
  ChatResponse,
  StoredChatSession,
  RecentChatSummary,
  chatArchiveStorageKey,
  currentSessionStorageKey,
  maxRecentChats,
  welcomeMessage,
} from '../types';
import {
  getSessionStorage,
  getBrowserStorage,
  parseStoredArchive,
  saveStoredArchive,
  buildRecentChatSummary,
  createSessionId,
  getOrCreateSessionId,
  normalizeHistoryRole,
  downloadFromBase64,
} from '../utils';

export interface UseChatReturn {
  sessionId: string;
  studentId: string;
  messages: ChatMessage[];
  chatArchive: StoredChatSession[];
  hasHydratedStorage: boolean;
  outputFormat: 'markdown' | 'pdf' | 'doc';
  showOutputOptions: boolean;
  isSending: boolean;
  error: string | null;
  recentChats: RecentChatSummary[];
  latestAssistant: ChatMessage | undefined;
  setStudentId: (id: string) => void;
  setMessages: (messages: ChatMessage[] | ((prev: ChatMessage[]) => ChatMessage[])) => void;
  setOutputFormat: (format: 'markdown' | 'pdf' | 'doc') => void;
  setShowOutputOptions: (show: boolean) => void;
  setError: (error: string | null) => void;
  handleOpenSession: (sessionId: string) => void;
  handleNewChat: () => void;
  handleSubmit: (
    trimmedMessage: string,
    selectedImage: string | null,
    imagePreview: string | null,
    selectedPdfSafeName?: string | null,
    selectedPdfName?: string | null,
    pdfTokenCount?: number | null,
    pdfSnippet?: string | null,
  ) => Promise<boolean>;
  handleShareSession: () => Promise<void>;
  handleExportSession: () => void;
}

export function useChat(): UseChatReturn {
  const [sessionId, setSessionId] = useState('');
  const [studentId, setStudentId] = useState('');
  const [messages, setMessages] = useState<ChatMessage[]>([welcomeMessage]);
  const [chatArchive, setChatArchive] = useState<StoredChatSession[]>([]);
  const [hasHydratedStorage, setHasHydratedStorage] = useState(false);
  const [outputFormat, setOutputFormat] = useState<'markdown' | 'pdf' | 'doc'>('markdown');
  const [showOutputOptions, setShowOutputOptions] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const latestAssistant = useMemo(() => {
    return [...messages].reverse().find((message) => message.role === 'assistant');
  }, [messages]);

  const recentChats = useMemo(() => {
    return [...chatArchive]
      .sort((left, right) => {
        return new Date(right.updatedAt).getTime() - new Date(left.updatedAt).getTime();
      })
      .map(buildRecentChatSummary);
  }, [chatArchive]);

  // Initialize session ID on mount
  useEffect(() => {
    if (typeof window === 'undefined') {
      setSessionId(getOrCreateSessionId());
      return;
    }

    const querySessionId = new URL(window.location.href).searchParams.get('session');
    const nextSessionId = querySessionId || getOrCreateSessionId();

    const sessionStorageRef = getSessionStorage();
    if (sessionStorageRef) {
      sessionStorageRef.setItem(currentSessionStorageKey, nextSessionId);
    }

    setSessionId(nextSessionId);
  }, []);

  // Hydrate storage on mount
  useEffect(() => {
    const storage = getBrowserStorage();
    if (!storage) {
      setHasHydratedStorage(true);
      return;
    }

    setChatArchive(parseStoredArchive(storage));
    setHasHydratedStorage(true);
  }, []);

  // Load session messages and backend history
  useEffect(() => {
    if (!sessionId || !hasHydratedStorage) {
      return;
    }

    const storage = getBrowserStorage();
    if (!storage) {
      return;
    }

    const activeSession = parseStoredArchive(storage).find((session) => session.sessionId === sessionId);
    if (activeSession) {
      setMessages(activeSession.messages.length > 0 ? activeSession.messages : [welcomeMessage]);
      setStudentId(activeSession.studentId);
    } else {
      setMessages([welcomeMessage]);
      setStudentId('');
    }

    void loadBackendHistory(sessionId);
  }, [sessionId, hasHydratedStorage]);

  // Save messages to storage
  useEffect(() => {
    if (!sessionId || !hasHydratedStorage) {
      return;
    }

    const storage = getBrowserStorage();
    if (!storage) {
      return;
    }

    const nextSession: StoredChatSession = {
      sessionId,
      studentId: studentId.trim(),
      updatedAt: new Date().toISOString(),
      messages,
    };

    const currentArchive = parseStoredArchive(storage);
    const nextArchive = [nextSession, ...currentArchive.filter((session) => session.sessionId !== sessionId)].slice(
      0,
      maxRecentChats,
    );

    saveStoredArchive(storage, nextArchive);
    setChatArchive(nextArchive);
  }, [messages, studentId, sessionId, hasHydratedStorage]);

  async function loadBackendHistory(targetSessionId: string) {
    const response = await fetch(`/api/chat/${encodeURIComponent(targetSessionId)}/history`, {
      method: 'GET',
    });

    if (!response.ok) {
      return;
    }

    const data = (await response.json()) as { messages?: Array<{ role: string; content: string }> };
    const backendMessages = Array.isArray(data.messages)
      ? data.messages.map((message, index) => ({
          id: `backend-${targetSessionId}-${index}`,
          role: normalizeHistoryRole(message.role),
          content: typeof message.content === 'string' ? message.content : '',
        }))
      : [];

    if (backendMessages.length > 0) {
      setMessages(backendMessages);
    }
  }

  function handleOpenSession(nextSessionId: string) {
    const storage = getSessionStorage();
    if (storage) {
      storage.setItem(currentSessionStorageKey, nextSessionId);
    }

    if (typeof window !== 'undefined') {
      const url = new URL(window.location.href);
      url.searchParams.set('session', nextSessionId);
      window.history.replaceState({}, '', url.toString());
    }

    setSessionId(nextSessionId);
    void loadBackendHistory(nextSessionId);
  }

  function handleNewChat() {
    const nextSessionId = createSessionId();
    const storage = getSessionStorage();

    if (storage) {
      storage.setItem(currentSessionStorageKey, nextSessionId);
    }

    if (typeof window !== 'undefined') {
      const url = new URL(window.location.href);
      url.searchParams.set('session', nextSessionId);
      window.history.replaceState({}, '', url.toString());
    }

    setSessionId(nextSessionId);
    setError(null);
    setStudentId('');
    setMessages([welcomeMessage]);
    setOutputFormat('markdown');
    setShowOutputOptions(false);
  }

  async function handleShareSession() {
    if (typeof window === 'undefined' || !sessionId) {
      return;
    }

    const url = new URL(window.location.href);
    url.searchParams.set('session', sessionId);

    try {
      await navigator.clipboard.writeText(url.toString());
      setError('Share link copied to clipboard.');
    } catch {
      setError('Could not copy link automatically. Please copy the URL manually.');
    }
  }

  function handleExportSession() {
    if (!sessionId || messages.length === 0 || typeof window === 'undefined') {
      return;
    }

    const lines = messages.map((message) => {
      const role = message.role.toUpperCase();
      return `[${role}] ${message.content}`;
    });

    const content = `MKU Support Hub Session: ${sessionId}\n\n${lines.join('\n\n')}`;
    const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
    const objectUrl = URL.createObjectURL(blob);
    const anchor = document.createElement('a');

    anchor.href = objectUrl;
    anchor.download = `mku-session-${sessionId}.txt`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(objectUrl);
  }

  async function handleSubmit(
    trimmedMessage: string,
    selectedImage: string | null,
    imagePreview: string | null,
    selectedPdfSafeName?: string | null,
    selectedPdfName?: string | null,
    pdfTokenCount?: number | null,
    pdfSnippet?: string | null,
  ): Promise<boolean> {
    if ((!trimmedMessage && !selectedImage && !selectedPdfSafeName) || isSending) {
      return false;
    }

    const userMessage: ChatMessage = {
      id: `user-${Date.now()}`,
      role: 'user',
      content: trimmedMessage || 'Shared an image for assistance.',
      image: imagePreview || null,
      pdf_attachment: selectedPdfSafeName ? {
        filename: selectedPdfSafeName,
        display_name: selectedPdfName || selectedPdfSafeName,
        token_count: pdfTokenCount || null,
        snippet: pdfSnippet || null,
        uploaded_at: new Date().toISOString(),
      } : null,
    };

    const assistantMessageId = `assistant-${Date.now()}`;

    setMessages((current: ChatMessage[]) => [
      ...current,
      userMessage,
      {
        id: assistantMessageId,
        role: 'assistant',
        content: '',
      },
    ]);
    setError(null);
    setIsSending(true);

    const effectiveOutputFormat = showOutputOptions ? outputFormat : 'markdown';

    try {
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          session_id: sessionId,
          message: trimmedMessage,
          student_id: studentId.trim() || undefined,
          image: selectedImage || undefined,
          pdf_filename: selectedPdfSafeName || undefined,
                    pdf_metadata: selectedPdfSafeName ? {
                      filename: selectedPdfSafeName,
                      display_name: selectedPdfName || selectedPdfSafeName,
                      token_count: pdfTokenCount || null,
                      snippet: pdfSnippet || null,
                      uploaded_at: new Date().toISOString(),
                    } : undefined,
          output_format: effectiveOutputFormat,
          stream: effectiveOutputFormat === 'markdown',
        }),
      });

      if (!response.ok) {
        const data = (await response.json().catch(() => null)) as Partial<ChatResponse> & { detail?: string } | null;
        throw new Error(data?.detail ?? 'The support agent could not process your request.');
      }

      const contentType = response.headers.get('content-type') ?? '';

      if (outputFormat === 'markdown' && contentType.includes('text/plain') && response.body) {
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let streamedText = '';

        while (true) {
          const { done, value } = await reader.read();
          if (done) {
            break;
          }

          streamedText += decoder.decode(value, { stream: true });
          setMessages((current: ChatMessage[]) =>
            current.map((message) =>
              message.id === assistantMessageId ? { ...message, content: streamedText } : message,
            ),
          );
        }
      } else {
        const data = (await response.json()) as Partial<ChatResponse> & { detail?: string };
        const responseText = data.response;

        if (typeof responseText !== 'string') {
          throw new Error('The backend returned an invalid chat payload.');
        }

        setMessages((current: ChatMessage[]) =>
          current.map((message) =>
            message.id === assistantMessageId ? { ...message, content: responseText, escalated: data.escalated ?? false } : message,
          ),
        );

        if (data.file_base64 && data.file_name && data.file_mime) {
          downloadFromBase64(data.file_base64, data.file_name, data.file_mime);
          setError(`Generated ${data.output_format?.toUpperCase() || 'file'} downloaded.`);
        }
      }
    } catch (submitError) {
      const message = submitError instanceof Error ? submitError.message : 'Unexpected request failure.';
      setError(message);
      setMessages((current: ChatMessage[]) => [
        ...current.filter((chatMessage) => chatMessage.id !== assistantMessageId),
        { id: `error-${Date.now()}`, role: 'system', content: message },
      ]);
      return false;
    } finally {
      setIsSending(false);
    }
    return true;
  }

  return {
    sessionId,
    studentId,
    messages,
    chatArchive,
    hasHydratedStorage,
    outputFormat,
    showOutputOptions,
    isSending,
    error,
    recentChats,
    latestAssistant,
    setStudentId,
    setMessages,
    setOutputFormat,
    setShowOutputOptions,
    setError,
    handleOpenSession,
    handleNewChat,
    handleSubmit,
    handleShareSession,
    handleExportSession,
  };
}
