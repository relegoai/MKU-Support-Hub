import { ChatMessage, StoredChatSession, RecentChatSummary } from './types';

export function getSessionStorage() {
  if (typeof window === 'undefined' || typeof sessionStorage === 'undefined') {
    return null;
  }
  return sessionStorage;
}

export function getBrowserStorage() {
  if (typeof window === 'undefined' || typeof localStorage === 'undefined') {
    return null;
  }

  return localStorage;
}

export function parseStoredArchive(storage: Storage | null) {
  if (!storage) {
    return [] as StoredChatSession[];
  }

  const rawValue = storage.getItem('mku_chat_archive_v1');
  if (!rawValue) {
    return [] as StoredChatSession[];
  }

  try {
    const parsed = JSON.parse(rawValue) as StoredChatSession[];
    return Array.isArray(parsed)
      ? parsed.filter(
          (session) =>
            session &&
            typeof session.sessionId === 'string' &&
            typeof session.updatedAt === 'string' &&
            Array.isArray(session.messages),
        )
      : [];
  } catch {
    return [] as StoredChatSession[];
  }
}

export function saveStoredArchive(storage: Storage | null, archive: StoredChatSession[]) {
  if (!storage) {
    return;
  }

  storage.setItem('mku_chat_archive_v1', JSON.stringify(archive));
}

export function truncateText(value: string, maxLength: number) {
  const normalized = value.replace(/\s+/g, ' ').trim();
  if (normalized.length <= maxLength) {
    return normalized;
  }

  return `${normalized.slice(0, maxLength - 1)}…`;
}

export function buildRecentChatSummary(session: StoredChatSession): RecentChatSummary {
  const firstUserMessage = session.messages.find((message) => message.role === 'user');
  const lastVisibleMessage = [...session.messages].reverse().find((message) => message.role !== 'system');

  return {
    sessionId: session.sessionId,
    title: firstUserMessage ? truncateText(firstUserMessage.content, 34) : 'New chat',
    preview: lastVisibleMessage ? truncateText(lastVisibleMessage.content, 78) : 'No messages yet',
    updatedAt: session.updatedAt,
    messageCount: session.messages.length,
  };
}

export function formatChatTimestamp(value: string) {
  return new Intl.DateTimeFormat(undefined, {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  }).format(new Date(value));
}

export function createSessionId() {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) {
    // @ts-ignore - lib.dom types
    return (crypto as any).randomUUID();
  }

  return `session-${Date.now()}`;
}

export function getOrCreateSessionId() {
  const storage = getSessionStorage();
  if (!storage) {
    return createSessionId();
  }

  const stored = storage.getItem('mku_session_id');
  if (stored) {
    return stored;
  }

  const newSession = createSessionId();
  storage.setItem('mku_session_id', newSession);
  return newSession;
}

export function messageBubbleClass(role: ChatMessage['role']) {
  switch (role) {
    case 'user':
      return 'ml-auto rounded-tr-2xl bg-mku-blue text-white shadow-sm';
    case 'assistant':
      return 'mr-auto rounded-tl-2xl bg-gray-100 text-mku-text border border-gray-200';
    default:
      return 'mx-auto rounded-2xl bg-gray-50 text-mku-muted border border-gray-200';
  }
}

export function normalizeHistoryRole(role: string): ChatMessage['role'] {
  if (role === 'assistant' || role === 'user' || role === 'system') {
    return role;
  }
  return 'system';
}

export function downloadFromBase64(base64: string, fileName: string, mime: string) {
  if (typeof window === 'undefined') {
    return;
  }

  const binary = window.atob(base64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i);
  }

  const blob = new Blob([bytes], { type: mime || 'application/octet-stream' });
  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = objectUrl;
  anchor.download = fileName || `mku-output-${Date.now()}`;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(objectUrl);
}
