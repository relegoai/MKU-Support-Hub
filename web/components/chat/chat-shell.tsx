'use client';

import { ChangeEvent, FormEvent, useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { ArrowRight, Clock3, Download, LifeBuoy, Menu, MessageSquareText, Share2, Sparkles, ShieldCheck, X, Image as ImageIcon, Trash2, FileUp, Loader } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Textarea } from '@/components/ui/textarea';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import rehypeSanitize from 'rehype-sanitize';

import {
  quickPrompts,
} from './types';

import {
  formatChatTimestamp,
  messageBubbleClass,
  truncateText,
} from './utils';
import { useChat } from './hooks/useChat';
import { useFileHandlers } from './hooks/useFileHandlers';

export function ChatShell() {
  const [draft, setDraft] = useState('');
  const [isHistoryOpen, setIsHistoryOpen] = useState(false);
  const previousSessionIdRef = useRef<string | null>(null);

  const {
    sessionId,
    messages,
    isSending,
    error,
    setError,
    recentChats,
    handleOpenSession,
    handleNewChat,
    handleSubmit,
    handleShareSession,
    handleExportSession,
  } = useChat();

  const {
    selectedImage,
    imagePreview,
    selectedPdfName,
    selectedPdfSafeName,
    pdfTokenCount,
    pdfSnippet,
    isUploadingPdf,
    isDragging,
    fileInputRef,
    pdfInputRef,
    handleImageSelect,
    processPdfFile,
    processImageFile,
    clearImage,
    clearPdf,
    handleDrop,
    handleDragOver,
    handleDragLeave,
    handlePaste,
  } = useFileHandlers();

  useEffect(() => {
    if (previousSessionIdRef.current === null) {
      previousSessionIdRef.current = sessionId;
      return;
    }

    if (previousSessionIdRef.current !== sessionId) {
      clearImage();
      clearPdf();
      setDraft('');
      previousSessionIdRef.current = sessionId;
    }
  }, [sessionId, clearImage, clearPdf]);

  async function handleSubmitForm(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmedMessage = draft.trim();
    const imageToSend = selectedImage;
    const imagePreviewToSend = imagePreview;
    const pdfSafeNameToSend = selectedPdfSafeName;
    const pdfNameToSend = selectedPdfName;
    const pdfTokenCountToSend = pdfTokenCount;
    const pdfSnippetToSend = pdfSnippet;

    if (!trimmedMessage && !imageToSend && !pdfSafeNameToSend) {
      return;
    }

    // Attempt to submit; only clear attachments if successful.
    const success = await handleSubmit(
      trimmedMessage,
      imageToSend,
      imagePreviewToSend,
      pdfSafeNameToSend,
      pdfNameToSend,
      pdfTokenCountToSend,
      pdfSnippetToSend,
    );

    // If send succeeded, clear the composer. On failure, keep attachments for re-attach.
    if (success) {
      setDraft('');
      clearImage();
      clearPdf();
    }
  }

  function handlePdfSelectFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    processPdfFile(file, sessionId, '', setError);
  }

  return (
    <main className="relative min-h-screen overflow-hidden px-4 py-6 bg-gray-50 text-mku-text sm:px-6 lg:px-8">
      <div className="mx-auto flex min-h-[calc(100vh-3rem)] w-full max-w-7xl flex-col gap-6 lg:flex-row">
        <section className="relative flex-1 overflow-hidden rounded-[2rem] border border-gray-200 bg-white p-6 shadow-md sm:p-8">
          <div className="relative flex h-full flex-col gap-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="max-w-2xl space-y-4">
                <div className="flex items-center gap-3">
                  <div className="inline-flex items-center gap-2 rounded-full border border-blue-100 bg-blue-50 px-3 py-1 text-xs font-bold uppercase tracking-[0.22em] text-mku-blue">
                    <Sparkles className="h-3.5 w-3.5" />
                    MKU Support Hub
                  </div>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => setIsHistoryOpen(true)}
                    className="h-11 w-11 rounded-full border border-gray-200 bg-white text-gray-700 shadow-sm hover:border-mku-blue/30 hover:bg-blue-50 hover:text-mku-blue"
                    aria-label="Open recent chats"
                  >
                    <Menu className="h-5 w-5" />
                  </Button>
                  <Button
                    type="button"
                    variant="secondary"
                    onClick={handleNewChat}
                    className="h-11 rounded-full border border-gray-200 bg-white px-4 text-sm font-semibold text-gray-700 shadow-sm hover:border-mku-blue/30 hover:bg-blue-50 hover:text-mku-blue"
                    aria-label="Start a new chat"
                  >
                    New chat
                  </Button>
                  <Link
                    href="/admin"
                    className="inline-flex h-11 items-center rounded-full border border-gray-200 bg-white px-4 text-sm font-semibold text-gray-700 shadow-sm transition-all hover:border-mku-blue/30 hover:bg-blue-50 hover:text-mku-blue"
                  >
                    Admin
                  </Link>
                </div>
              </div>
            </div>

            <div className="grid flex-1 gap-4 lg:grid-cols-[1.6fr_0.9fr]">
              <Card className="flex min-h-[520px] flex-col bg-white border border-gray-200 shadow-md">
                <CardHeader className="border-b border-mku-border pb-4">
                  <CardTitle className="text-2xl font-bold text-mku-blue">Support Assistant</CardTitle>
                  <div className="mt-2 text-xl font-semibold text-gray-800">
                    24/7 Intelligent Support for MKU Students.
                  </div>
                </CardHeader>

                <CardContent className="flex flex-1 flex-col gap-4 overflow-hidden pt-6">
                  <div className="flex-1 space-y-4 overflow-y-auto pr-1">
                    {messages.map((message) => (
                      <div
                        key={message.id}
                        className={`max-w-[84%] lg:max-w-[72%] rounded-3xl px-4 py-3 text-sm leading-6 shadow-sm ${messageBubbleClass(message.role)}`}
                      >
                        {message.role === 'assistant' && !message.content && isSending ? (
                          <div className="flex items-center gap-2 py-1">
                            <Loader className="h-4 w-4 animate-spin text-gray-600" />
                            <span className="text-gray-600 italic">Thinking...</span>
                          </div>
                        ) : (
                          <div className="prose max-w-full dark:prose-invert">
                            <ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeSanitize]}>
                              {message.content}
                            </ReactMarkdown>
                            {message.role === 'assistant' && isSending && message.content ? (
                              <span className="animate-stream-cursor text-gray-800" />
                            ) : null}
                          </div>
                        )}
                              {message.image ? (
                                <div className="mt-3 w-fit max-w-full">
                                  <img src={message.image} alt="attachment" className="max-h-48 max-w-[22rem] rounded-lg object-contain shadow-sm" />
                                </div>
                              ) : null}
                                                      {message.pdf_attachment ? (
                                                        <div className="mt-3 inline-flex items-center gap-2 rounded-lg border border-blue-200 bg-blue-50 px-3 py-2 text-xs text-blue-700">
                                                          <FileUp className="h-3.5 w-3.5" />
                                                          <span className="font-medium truncate max-w-xs">{message.pdf_attachment.display_name}</span>
                                                          {message.pdf_attachment.token_count ? (
                                                            <span className="ml-1 text-blue-600">• {message.pdf_attachment.token_count.toLocaleString()} tokens</span>
                                                          ) : null}
                                                        </div>
                                                      ) : null}
                        {message.escalated ? (
                          <div className="mt-2 inline-flex items-center gap-1.5 rounded-full border border-mku-gold/30 bg-mku-gold/10 px-2.5 py-1 text-[11px] font-semibold uppercase tracking-[0.2em] text-mku-text">
                            <ShieldCheck className="h-3.5 w-3.5 text-mku-blue" />
                            Escalated
                          </div>
                        ) : null}
                      </div>
                    ))}
                  </div>

                  {error ? (
                    <div className="rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
                      {error}
                    </div>
                  ) : null}

                    <form onSubmit={handleSubmitForm} className="space-y-3 border-t border-mku-border pt-4">
                      <div
                        className={`relative rounded-2xl border border-gray-300 bg-gray-50 p-3 transition-all ${
                          isDragging ? 'ring-2 ring-dashed ring-[#245B82]/40' : ''
                        }`}
                        onDrop={handleDrop}
                        onDragOver={handleDragOver}
                        onDragLeave={handleDragLeave}
                      >
                        {imagePreview ? (
                          <div className="relative mb-3 w-full rounded-xl border border-gray-300 bg-white p-2">
                            <img src={imagePreview} alt="Preview" className="max-h-28 w-full rounded-lg object-contain" />
                            <button
                              type="button"
                              onClick={clearImage}
                              className="absolute right-2 top-2 rounded-lg border border-gray-300 bg-white p-1.5 shadow-sm hover:bg-gray-100"
                              aria-label="Remove image"
                            >
                              <Trash2 className="h-4 w-4 text-gray-600" />
                            </button>
                          </div>
                        ) : null}

                        {isUploadingPdf ? (
                          <div className="mb-3 rounded-xl border border-amber-200 bg-amber-50 p-3 animate-pulse">
                            <div className="flex items-center gap-2">
                              <Loader className="h-4 w-4 animate-spin text-amber-600" />
                              <span className="text-sm font-semibold text-amber-900">Processing PDF...</span>
                            </div>
                          </div>
                        ) : selectedPdfSafeName ? (
                          <div className="mb-3 rounded-xl border border-gray-200 bg-white p-3 shadow-sm animate-in fade-in duration-300">
                            <div className="flex items-start justify-between gap-3">
                              <div className="min-w-0">
                                <div className="flex items-center gap-2 text-sm font-medium text-gray-800">
                                  <FileUp className="h-4 w-4 text-mku-blue" />
                                  <span className="truncate">{selectedPdfName}</span>
                                </div>
                                <div className="mt-1 text-xs text-gray-500">
                                  Attached PDF {pdfTokenCount ? `• ${pdfTokenCount.toLocaleString()} tokens indexed` : ''}
                                </div>
                              </div>
                              <Button
                                type="button"
                                variant="ghost"
                                size="sm"
                                onClick={clearPdf}
                                className="h-8 rounded-full border border-gray-200 bg-white text-gray-600 hover:border-mku-blue/30 hover:text-mku-blue"
                              >
                                Remove
                              </Button>
                            </div>
                            {pdfSnippet ? <div className="mt-2 text-sm leading-6 text-gray-700">{pdfSnippet}</div> : null}
                          </div>
                        ) : null}

                        <Textarea
                          value={draft}
                          onChange={(event: ChangeEvent<HTMLTextAreaElement>) => setDraft(event.target.value)}
                          onPaste={handlePaste}
                          placeholder="Type your MKU support question here... You can attach images and PDFs for analysis."
                          className="min-h-[100px] w-full resize-none border-0 bg-transparent px-1 py-1 pr-20 text-gray-800 placeholder-gray-400 shadow-none focus-visible:ring-0"
                          aria-label="Message"
                        />
                        <input
                          ref={fileInputRef}
                          type="file"
                          accept="image/*"
                          onChange={handleImageSelect}
                          className="hidden"
                          aria-label="Upload image"
                        />
                        <input
                          ref={pdfInputRef}
                          type="file"
                          accept="application/pdf"
                          onChange={handlePdfSelectFile}
                          className="hidden"
                          aria-label="Upload PDF"
                        />
                        <div className="absolute bottom-3 right-3 flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => pdfInputRef.current?.click()}
                            disabled={isUploadingPdf}
                            className="h-9 w-9 rounded-lg border border-gray-300 bg-white flex items-center justify-center text-gray-600 hover:bg-blue-50 hover:border-[#245B82] hover:text-[#245B82] transition-colors shadow-sm disabled:opacity-50 disabled:cursor-not-allowed"
                            title={isUploadingPdf ? "Uploading PDF... Please wait" : "Upload PDF to analyze"}
                            aria-label="Upload PDF"
                          >
                            {isUploadingPdf ? (
                              <Loader className="h-4 w-4 animate-spin text-amber-600" />
                            ) : (
                              <FileUp className="h-4 w-4" />
                            )}
                          </button>
                          <button
                            type="button"
                            onClick={() => fileInputRef.current?.click()}
                            disabled={isUploadingPdf}
                            className="h-9 w-9 rounded-lg border border-gray-300 bg-white flex items-center justify-center text-gray-600 hover:bg-blue-50 hover:border-[#245B82] hover:text-[#245B82] transition-colors shadow-sm disabled:opacity-50 disabled:cursor-not-allowed"
                            title="Attach image for the agent to analyze"
                            aria-label="Attach image"
                          >
                            <ImageIcon className="h-5 w-5" />
                          </button>
                        </div>
                      </div>
                      <div className="flex items-center justify-end pt-1 gap-2">
                        <Button
                          type="submit"
                          size="lg"
                          disabled={isSending || isUploadingPdf || (!draft.trim() && !selectedImage && !selectedPdfSafeName)}
                          className="bg-mku-blue hover:bg-mku-blueDark text-white shadow-sm disabled:opacity-50 disabled:cursor-not-allowed transition-opacity"
                          title={isUploadingPdf ? "Wait for PDF upload to finish" : isSending ? "Processing your message... Please wait" : "Send message to AI assistant"}
                        >
                          {isSending ? (
                            <>
                              <Loader className="h-4 w-4 animate-spin mr-1" />
                              Processing...
                            </>
                          ) : (
                            <>
                              Send message
                              <ArrowRight className="h-4 w-4" />
                            </>
                          )}
                        </Button>
                      </div>
                    </form>
                </CardContent>
              </Card>

              <div className="grid gap-4">
                <Card className="bg-white border border-gray-200 shadow-md">
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2 text-base font-bold text-mku-text">
                      <MessageSquareText className="h-4 w-4 text-mku-blue" />
                      Quick prompts
                    </CardTitle>
                    <CardDescription className="text-mku-muted">Start with common student support requests.</CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    {quickPrompts.map((prompt) => (
                      <button
                        key={prompt}
                        type="button"
                        onClick={() => setDraft(prompt)}
                        className="w-full text-left px-4 py-3 bg-white border border-gray-300 rounded-xl hover:bg-blue-50 hover:border-[#245B82] hover:text-[#245B82] transition-colors text-gray-700"
                      >
                        {prompt}
                      </button>
                    ))}
                  </CardContent>
                </Card>

                <Card className="bg-white border border-gray-200 shadow-md">
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2 text-base text-mku-text">
                      <LifeBuoy className="h-4 w-4 text-mku-gold" />
                      How it Works
                    </CardTitle>
                    <CardDescription className="text-mku-muted">
                      This conversational assistant provides instant, 24/7 support to help MKU students navigate any university-related issue faster.
                    </CardDescription>
                  </CardHeader>
                  <CardContent className="space-y-4 text-sm leading-6 text-mku-muted">
                    <p>
                      Log in and chat about anything you need. Whether you are troubleshooting VLMS access, checking fee balances, navigating exam schedules, or just looking for general campus guidance, the AI is equipped to help.
                    </p>
                    <p>
                      If your inquiry requires a human touch, it automatically escalates your case to the correct MKU department.
                    </p>
                  </CardContent>
                </Card>
              </div>
            </div>
          </div>
        </section>

        <aside
          className={`fixed inset-y-0 left-0 z-50 w-full max-w-sm border-r border-gray-200 bg-white shadow-[0_24px_80px_rgba(15,23,42,0.18)] transition-transform duration-300 ease-out ${
            isHistoryOpen ? 'translate-x-0' : '-translate-x-full'
          }`}
          aria-hidden={!isHistoryOpen}
        >
          <div className="flex h-full flex-col">
            <div className="flex items-start justify-between gap-4 border-b border-gray-100 px-5 py-5">
              <div>
                <div className="inline-flex items-center gap-2 rounded-full border border-gray-200 bg-gray-50 px-3 py-1 text-xs font-semibold uppercase tracking-[0.2em] text-gray-700">
                  <Clock3 className="h-3.5 w-3.5 text-mku-blue" />
                  Recent chats
                </div>
                <p className="mt-2 text-sm leading-6 text-gray-500">
                  Continue a previous conversation without adding clutter to the main workspace.
                </p>
                <div className="mt-3 flex items-center gap-2">
                  <button
                    type="button"
                    onClick={handleShareSession}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-gray-200 bg-white px-2.5 py-1.5 text-xs font-medium text-gray-600 hover:border-mku-blue/30 hover:text-mku-blue"
                  >
                    <Share2 className="h-3.5 w-3.5" />
                    Share
                  </button>
                  <button
                    type="button"
                    onClick={handleExportSession}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-gray-200 bg-white px-2.5 py-1.5 text-xs font-medium text-gray-600 hover:border-mku-blue/30 hover:text-mku-blue"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Export
                  </button>
                </div>
              </div>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => setIsHistoryOpen(false)}
                className="h-9 w-9 rounded-full border border-gray-200 bg-white text-gray-600 hover:border-gray-300 hover:bg-gray-50"
                aria-label="Close recent chats"
              >
                <X className="h-4 w-4" />
              </Button>
            </div>

            <div className="flex-1 overflow-y-auto px-4 py-4">
              {recentChats.length > 0 ? (
                <div className="space-y-3">
                  {recentChats.map((chat) => {
                    const isCurrentSession = chat.sessionId === sessionId;

                    return (
                      <button
                        key={chat.sessionId}
                        type="button"
                        onClick={() => handleOpenSession(chat.sessionId)}
                        className={`w-full rounded-2xl border p-4 text-left transition-all duration-200 ${
                          isCurrentSession
                            ? 'border-mku-blue/30 bg-blue-50 shadow-sm'
                            : 'border-gray-200 bg-gray-50 hover:border-mku-blue/25 hover:bg-blue-50/60'
                        }`}
                      >
                        <div className="flex items-start justify-between gap-3">
                          <div className="min-w-0 flex-1">
                            <div className="flex items-center gap-2">
                              <span className="truncate text-sm font-semibold text-mku-text">{chat.title}</span>
                              {isCurrentSession ? (
                                <span className="rounded-full border border-mku-blue/20 bg-white px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.18em] text-mku-blue">
                                  Current
                                </span>
                              ) : null}
                            </div>
                            <p className="mt-1 truncate text-sm leading-6 text-gray-500">{chat.preview}</p>
                          </div>
                          <Clock3 className="h-4 w-4 flex-shrink-0 text-gray-400" />
                        </div>
                        <div className="mt-3 flex items-center justify-between text-xs text-gray-400">
                          <span>{chat.messageCount} messages</span>
                          <span>{formatChatTimestamp(chat.updatedAt)}</span>
                        </div>
                      </button>
                    );
                  })}
                </div>
              ) : (
                <div className="flex h-full flex-col items-center justify-center rounded-3xl border border-dashed border-gray-200 bg-gray-50 px-6 py-10 text-center">
                  <div className="inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-white text-mku-blue shadow-sm">
                    <MessageSquareText className="h-5 w-5" />
                  </div>
                  <h3 className="mt-4 text-base font-semibold text-mku-text">No recent chats yet</h3>
                  <p className="mt-2 text-sm leading-6 text-gray-500">
                    Your previous conversations will appear here once you start chatting.
                  </p>
                </div>
              )}
            </div>
          </div>
        </aside>

        <button
          type="button"
          aria-label="Close recent chats overlay"
          onClick={() => setIsHistoryOpen(false)}
          className={`fixed inset-0 z-40 bg-slate-950/20 transition-opacity duration-300 ${
            isHistoryOpen ? 'pointer-events-auto opacity-100' : 'pointer-events-none opacity-0'
          }`}
        />
      </div>
    </main>
  );
}
