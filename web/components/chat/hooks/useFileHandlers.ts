'use client';

import { ChangeEvent, useRef, useState } from 'react';
import { PdfUploadResponse } from '../types';

export interface UseFileHandlersReturn {
  selectedImage: string | null;
  imagePreview: string | null;
  selectedPdfName: string | null;
  selectedPdfSafeName: string | null;
  pdfTokenCount: number | null;
  pdfSnippet: string | null;
  isUploadingPdf: boolean;
  isDragging: boolean;
  fileInputRef: React.MutableRefObject<HTMLInputElement | null>;
  pdfInputRef: React.MutableRefObject<HTMLInputElement | null>;
  error: string | null;
  handleImageSelect: (event: ChangeEvent<HTMLInputElement>) => void;
  processPdfFile: (file: File, sessionId: string, studentId: string, setError: (err: string | null) => void) => Promise<void>;
  processImageFile: (file: File, setError: (err: string | null) => void) => void;
  clearImage: () => void;
  clearPdf: () => void;
  handleDrop: (event: React.DragEvent<HTMLDivElement>) => void;
  handleDragOver: (event: React.DragEvent<HTMLDivElement>) => void;
  handleDragLeave: () => void;
  handlePaste: (event: React.ClipboardEvent<HTMLTextAreaElement>) => void;
}

export function useFileHandlers(): UseFileHandlersReturn {
  const [selectedImage, setSelectedImage] = useState<string | null>(null);
  const [imagePreview, setImagePreview] = useState<string | null>(null);
  const [selectedPdfName, setSelectedPdfName] = useState<string | null>(null);
  const [selectedPdfSafeName, setSelectedPdfSafeName] = useState<string | null>(null);
  const [pdfTokenCount, setPdfTokenCount] = useState<number | null>(null);
  const [pdfSnippet, setPdfSnippet] = useState<string | null>(null);
  const [isUploadingPdf, setIsUploadingPdf] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const pdfInputRef = useRef<HTMLInputElement>(null);

  function handleImageSelect(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    processImageFile(file, setError);
  }

  async function processPdfFile(file: File, sessionId: string, studentId: string, setErrorCb: (err: string | null) => void) {
    if (file.type !== 'application/pdf') {
      setErrorCb('Please select a valid PDF file.');
      return;
    }

    const maxSizeMb = 20;
    if (file.size > maxSizeMb * 1024 * 1024) {
      setErrorCb(`PDF must be less than ${maxSizeMb}MB`);
      return;
    }

    setIsUploadingPdf(true);
    setError(null);
    clearImage(); // Clear any selected image when PDF is selected

    const fd = new FormData();
    fd.append('file', file);

    try {
      const url = `/api/pdf/upload?session_id=${encodeURIComponent(sessionId)}${studentId.trim() ? `&student_id=${encodeURIComponent(studentId.trim())}` : ''}`;
      const resp = await fetch(url, {
        method: 'POST',
        body: fd,
      });

      if (!resp.ok) {
        const data = await resp.json().catch(() => null);
        throw new Error(data?.detail || 'Upload failed');
      }

      const data = (await resp.json()) as PdfUploadResponse | null;
      setSelectedPdfName(file.name);
      if (data?.filename) setSelectedPdfSafeName(data.filename || null);
      setPdfTokenCount(data?.token_count ?? null);
      if (data?.extracted_text_snippet) setPdfSnippet(data.extracted_text_snippet || null);
      setError(null);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Upload failed';
      setError(msg);
      setErrorCb(msg);
    } finally {
      setIsUploadingPdf(false);
    }
  }

  function processImageFile(file: File, setErrorCb: (err: string | null) => void) {
    if (!file.type.startsWith('image/')) {
      setErrorCb('Please select a valid image file (PNG, JPEG, etc.)');
      return;
    }

    if (file.size > 5 * 1024 * 1024) {
      setErrorCb('Image must be less than 5MB');
      return;
    }

    clearPdf(); // Clear any selected PDF when image is selected

    const reader = new FileReader();
    reader.onload = (e) => {
      const dataUrl = e.target?.result as string;
      if (dataUrl) {
        setSelectedImage(dataUrl);
        setImagePreview(dataUrl);
        setError(null);
        setErrorCb(null);
      }
    };
    reader.readAsDataURL(file);
  }

  function clearImage() {
    setSelectedImage(null);
    setImagePreview(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  }

  function clearPdf() {
    setSelectedPdfName(null);
    setSelectedPdfSafeName(null);
    setPdfTokenCount(null);
    setPdfSnippet(null);
    if (pdfInputRef.current) {
      pdfInputRef.current.value = '';
    }
  }

  function handleDrop(event: React.DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setIsDragging(false);
    const file = event.dataTransfer.files?.[0];
    if (file) {
      processImageFile(file, setError);
    }
  }

  function handleDragOver(event: React.DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setIsDragging(true);
  }

  function handleDragLeave() {
    setIsDragging(false);
  }

  function handlePaste(event: React.ClipboardEvent<HTMLTextAreaElement>) {
    const items = event.clipboardData && event.clipboardData.items;
    if (!items) return;

    for (let i = 0; i < items.length; i++) {
      const item = items[i];
      if (item.kind === 'file' && item.type.startsWith('image/')) {
        const file = item.getAsFile();
        if (file) {
          event.preventDefault();
          processImageFile(file, setError);
          break;
        }
      }
    }
  }

  return {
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
    error,
    handleImageSelect,
    processPdfFile,
    processImageFile,
    clearImage,
    clearPdf,
    handleDrop,
    handleDragOver,
    handleDragLeave,
    handlePaste,
  };
}
