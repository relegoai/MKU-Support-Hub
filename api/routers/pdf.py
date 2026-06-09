from fastapi import APIRouter, Depends, File, UploadFile, HTTPException
import hashlib
import glob
import logging
import os
import time

from api.middleware.auth import verify_api_key
from mku_agents.tools.shared_tools import (
    save_chat_message,
    record_usage_event,
    is_rate_limited,
    extract_text_from_pdf,
    store_pdf_chunks,
    create_knowledge_upload_record,
    update_knowledge_upload_status,
    verify_upload_quality,
)
from mku_agents.team import analyze_pdf_with_agent
from api.utils.output_formatter import build_formatted_output
import tiktoken

router = APIRouter(prefix="/pdf", tags=["PDF"])
logger = logging.getLogger(__name__)

PDF_STORAGE_DIR = os.path.join(os.getcwd(), "knowledge_base", "pdfs")
os.makedirs(PDF_STORAGE_DIR, exist_ok=True)
SUPPORTED_PDF_MIME_TYPES = {"application/pdf", "application/x-pdf"}


def count_tokens(text: str) -> int:
    if not text:
        return 0
    encoder = tiktoken.get_encoding("cl100k_base")
    return len(encoder.encode(text))


@router.post("/upload")
async def upload_pdf(
    session_id: str,
    student_id: str | None = None,
    file: UploadFile = File(...),
    api_key: str = Depends(verify_api_key),
):
    """Upload a PDF, extract text, and record usage.

    Returns extracted text snippet and stored filename.
    """
    # Basic validation
    filename = os.path.basename(
        file.filename or f"upload_{int(time.time())}.pdf"
    )
    contents = await file.read()
    size_bytes = len(contents)

    if size_bytes == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    if not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported.",
        )

    content_type = (file.content_type or "").lower()
    if content_type and content_type not in SUPPORTED_PDF_MIME_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported.",
        )

    max_size_mb = int(os.getenv("MAX_PDF_SIZE_MB", "20"))
    if size_bytes > max_size_mb * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"PDF too large. Max size is {max_size_mb} MB.",
        )

    content_hash = hashlib.sha256(contents).hexdigest()

    # Rate limit check
    limited, reason = is_rate_limited(
        session_id,
        has_image=False,
        has_pdf=True,
    )
    if limited:
        raise HTTPException(
            status_code=429,
            detail=reason or "Rate limit exceeded.",
        )

    # Save file
    safe_name = f"{session_id}_{int(time.time())}_{filename}"
    file_path = os.path.join(PDF_STORAGE_DIR, safe_name)
    upload_id: int | None = None

    try:
        upload_id = create_knowledge_upload_record(
            requested_by=student_id or session_id,
            original_filename=filename,
            stored_filename=safe_name,
            category="pdf",
            mime_type=content_type or "application/pdf",
            file_size_bytes=size_bytes,
            content_hash=content_hash,
            status="processing",
        )

        with open(file_path, "wb") as f:
            f.write(contents)
    except Exception as e:
        logger.exception("[File Save Error] %s", e)
        if upload_id is not None:
            try:
                update_knowledge_upload_status(
                    upload_id,
                    "failed",
                    error_message="Failed to save uploaded PDF.",
                )
            except Exception as status_error:
                logger.warning("[Upload Status Error] %s", status_error)
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass
        raise HTTPException(
            status_code=500,
            detail="Failed to save uploaded PDF.",
        )

    # Extract text
    try:
        extracted = extract_text_from_pdf(file_path)
    except Exception as e:
        logger.warning("[PDF Extract Error] %s", e)
        extracted = ""

    if not extracted.strip():
        if upload_id is not None:
            try:
                update_knowledge_upload_status(
                    upload_id,
                    "failed",
                    error_message=(
                        "Uploaded PDF does not contain readable text."
                    ),
                )
            except Exception as status_error:
                logger.warning("[Upload Status Error] %s", status_error)
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass
        raise HTTPException(
            status_code=400,
            detail="Uploaded PDF does not contain readable text.",
        )

    # Save a note to chat history
    save_chat_message(
        session_id,
        "user",
        f"Uploaded PDF: {safe_name}",
        student_id,
    )

    # Persist chunk embeddings for large-document retrieval.
    try:
        chunk_count = store_pdf_chunks(
            session_id=session_id,
            file_name=safe_name,
            file_path=file_path,
        )
    except Exception as chunk_error:
        logger.warning("[PDF Chunk Warning] %s", chunk_error)
        chunk_count = 0

    # Record usage
    record_usage_event(
        session_id=session_id,
        student_id=student_id,
        has_image=False,
        streamed=False,
        status="ok",
        has_pdf=True,
    )

    if upload_id is not None:
        try:
            update_knowledge_upload_status(upload_id, "completed")
        except Exception as status_error:
            logger.warning("[Upload Status Error] %s", status_error)

    return {
        "session_id": session_id,
        "upload_id": upload_id,
        "status": "completed",
        "filename": safe_name,
        "original_filename": filename,
        "file_size_bytes": size_bytes,
        "content_hash": content_hash,
        "extracted_text_snippet": extracted[:200],
        "chunk_count": chunk_count,
        "token_count": count_tokens(extracted),
    }


@router.post("/analyze")
async def analyze_pdf(
    session_id: str,
    filename: str,
    action: str = "auto",
    question: str | None = None,
    output_format: str | None = None,
    api_key: str = Depends(verify_api_key),
):
    """Analyze an already uploaded PDF and optionally generate a file.

    - action: one of 'summary', 'question', 'generate'
    - filename: the stored safe filename returned by `/upload`
    - question: used when action == 'question'
    - output_format: when action == 'generate', one of 'markdown','pdf','doc'
    """
    file_path = _resolve_pdf_path(filename)
    if file_path is None or not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="PDF not found")

    try:
        result_text, resolved_action, resolved_output_format = (
            await analyze_pdf_with_agent(
                session_id=session_id,
                file_path=file_path,
                action=action,
                question=question,
                output_format=output_format,
            )
        )
    except Exception as e:
        print(f"[PDF Analyze Error] {e}")
        raise HTTPException(status_code=500, detail="Failed to analyze PDF")

    # Save assistant output to history
    try:
        assistant_history = (
            f"PDF analysis ({resolved_action or action}): {filename}\n\n"
            f"{result_text}"
        )
        save_chat_message(session_id, "assistant", assistant_history)
        record_usage_event(session_id=session_id, has_pdf=True, status="ok")
    except Exception:
        pass

    # If generation requested and output_format provided, build file
    selected_action = resolved_action or action
    selected_output_format = (
        resolved_output_format or output_format or "markdown"
    )

    if selected_action == "generate" and selected_output_format:
        out_fmt = selected_output_format.lower()
        if out_fmt in {"pdf", "doc"}:
            generated_name, generated_mime, generated_b64 = (
                build_formatted_output(
                    markdown_text=result_text,
                    output_format=out_fmt,
                    session_id=session_id,
                )
            )
            return {
                "session_id": session_id,
                "response": result_text,
                "file_name": generated_name,
                "file_mime": generated_mime,
                "file_base64": generated_b64,
            }

    return {"session_id": session_id, "response": result_text}


@router.post("/cleanup")
async def cleanup_old_pdfs(
    days_old: int = 90,
    dry_run: bool = True,
    api_key: str = Depends(verify_api_key),
):
    """Clean up PDFs older than specified days. Set dry_run=false to actually delete.
    
    Returns count of files that would be deleted (or were deleted if dry_run=false).
    """
    cutoff_time = time.time() - (days_old * 86400)
    deleted_count = 0

    try:
        for pdf_path in _iter_stored_pdf_paths("*.pdf"):
            file_mtime = os.path.getmtime(pdf_path)

            if file_mtime < cutoff_time:
                if not dry_run:
                    try:
                        os.remove(pdf_path)
                        print(f"[PDF Cleanup] Deleted: {os.path.basename(pdf_path)}")
                    except Exception as e:
                        print(f"[PDF Cleanup Error] Could not delete {os.path.basename(pdf_path)}: {e}")
                        continue
                deleted_count += 1

        action = "would be deleted" if dry_run else "deleted"
        return {
            "success": True,
            "dry_run": dry_run,
            "days_old": days_old,
            "files_count": deleted_count,
            "message": f"{deleted_count} PDF file(s) {action}.",
        }
    except Exception as e:
        print(f"[PDF Cleanup Error] {e}")
        raise HTTPException(status_code=500, detail="Cleanup operation failed.")



@router.post("/verify")
async def verify_upload(
    upload_id: int,
    session_id: str,
    api_key: str = Depends(verify_api_key),
):
    """Run verification checks for a given upload. Lightweight surface for Phase 3.

    This reuses internal verification helpers and updates upload status.
    """
    try:
        result = verify_upload_quality(upload_id=upload_id, session_id=session_id)
        return result
    except Exception as e:
        logger.exception("Verification failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{session_id}/all")
async def delete_session_pdfs(
    session_id: str,
    api_key: str = Depends(verify_api_key),
):
    """Delete all PDFs associated with a specific session.

    Use when a user deletes their chat session.
    """
    deleted_count = 0

    try:
        safe_session_id = glob.escape(os.path.basename(session_id))
        for pdf_path in _iter_stored_pdf_paths(f"{safe_session_id}_*.pdf"):
            try:
                os.remove(pdf_path)
                deleted_count += 1
                print(f"[PDF Delete] Removed: {os.path.basename(pdf_path)}")
            except Exception as e:
                print(f"[PDF Delete Error] {e}")
                continue

        return {
            "success": True,
            "session_id": session_id,
            "deleted_count": deleted_count,
            "message": f"Deleted {deleted_count} PDF file(s) for session.",
        }
    except Exception as e:
        print(f"[PDF Delete Error] {e}")
        raise HTTPException(status_code=500, detail="Delete operation failed.")


def _resolve_pdf_path(filename: str) -> str | None:
    """Resolve a stored PDF filename and ensure it stays inside the storage dir."""
    storage_root = os.path.abspath(PDF_STORAGE_DIR)
    candidate_path = os.path.abspath(os.path.join(storage_root, filename))

    try:
        if os.path.commonpath([storage_root, candidate_path]) != storage_root:
            return None
    except ValueError:
        return None

    return candidate_path


def _iter_stored_pdf_paths(pattern: str) -> list[str]:
    """Return storage file matches that still resolve under PDF_STORAGE_DIR."""
    storage_root = os.path.abspath(PDF_STORAGE_DIR)
    matched_paths = glob.glob(os.path.join(storage_root, pattern))
    safe_paths: list[str] = []

    for matched_path in matched_paths:
        resolved = _resolve_pdf_path(os.path.basename(matched_path))
        if resolved is not None:
            safe_paths.append(resolved)

    return safe_paths
