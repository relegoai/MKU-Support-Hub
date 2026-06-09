import hashlib
import os
import time

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from api.middleware.auth import verify_admin_role
from mku_agents.tools.shared_tools import (
    create_knowledge_upload_record,
    ensure_audit_logs_table,
    ensure_embedding_api_metrics_table,
    log_audit_action,
    extract_text_from_pdf,
    store_pdf_chunks,
    update_knowledge_upload_status,
    ensure_knowledge_uploads_table,
    ingest_upload_to_mku_knowledge,
    create_ingestion_job,
    update_ingestion_job_status,
    get_ingestion_job,
)

router = APIRouter(prefix="/admin", tags=["Admin"])

PDF_STORAGE_DIR = os.path.join(os.getcwd(), "knowledge_base", "pdfs")
os.makedirs(PDF_STORAGE_DIR, exist_ok=True)
SUPPORTED_PDF_MIME_TYPES = {"application/pdf", "application/x-pdf"}


@router.post("/uploads/{upload_id}/approve")
async def approve_upload(upload_id: int, admin_user_id: str | None = Depends(verify_admin_role)):
    try:
        # Ingest approved upload into the global knowledge base.
        result = ingest_upload_to_mku_knowledge(upload_id, admin_user_id)
        log_audit_action("upload_approved", admin_user_id, upload_id, {"note": "approved via API", "ingest_result": result})
        return {"upload_id": upload_id, "status": "approved", "ingest": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/uploads/file")
async def upload_knowledge_file(
    file: UploadFile = File(...),
    auto_ingest: bool = False,
    admin_user_id: str | None = Depends(verify_admin_role),
):
    """Upload a knowledge-base PDF as admin and optionally ingest immediately."""
    filename = os.path.basename(file.filename or f"admin_upload_{int(time.time())}.pdf")
    content_type = (file.content_type or "").lower()
    contents = await file.read()
    size_bytes = len(contents)

    if size_bytes == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported for admin upload.")
    if content_type and content_type not in SUPPORTED_PDF_MIME_TYPES:
        raise HTTPException(status_code=400, detail="Only PDF files are supported for admin upload.")

    max_size_mb = int(os.getenv("MAX_PDF_SIZE_MB", "20"))
    if size_bytes > max_size_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"PDF too large. Max size is {max_size_mb} MB.")

    safe_name = f"admin_{int(time.time())}_{filename}"
    file_path = os.path.join(PDF_STORAGE_DIR, safe_name)
    content_hash = hashlib.sha256(contents).hexdigest()
    upload_id: int | None = None

    try:
        upload_id = create_knowledge_upload_record(
            requested_by=admin_user_id,
            original_filename=filename,
            stored_filename=safe_name,
            category="knowledge_base",
            mime_type=content_type or "application/pdf",
            file_size_bytes=size_bytes,
            content_hash=content_hash,
            status="processing",
        )

        with open(file_path, "wb") as f:
            f.write(contents)

        extracted = extract_text_from_pdf(file_path)
        if not extracted.strip():
            update_knowledge_upload_status(upload_id, "failed", error_message="Uploaded PDF does not contain readable text.")
            raise HTTPException(status_code=400, detail="Uploaded PDF does not contain readable text.")

        chunk_count = store_pdf_chunks(
            session_id=f"admin-upload-{upload_id}",
            file_name=safe_name,
            file_path=file_path,
        )

        ingest_result = None
        if auto_ingest:
            # Create a durable ingestion job record and start background worker thread.
            job_id = create_ingestion_job(upload_id, admin_user_id)

            import threading

            def _bg_ingest_job(u_id, admin_id, j_id):
                try:
                    log_audit_action("upload_auto_ingest_started", admin_id, u_id, {"note": "auto ingest started (job)", "job_id": j_id})
                    update_ingestion_job_status(j_id, "running")
                    result = ingest_upload_to_mku_knowledge(u_id, admin_id)
                    update_ingestion_job_status(j_id, "completed", result=result)
                    try:
                        log_audit_action("upload_auto_ingest_completed", admin_id, u_id, {"job_id": j_id, "result": result})
                    except Exception:
                        pass
                except Exception as err:
                    try:
                        update_ingestion_job_status(j_id, "failed", error_message=str(err))
                    except Exception:
                        pass

            thread = threading.Thread(target=_bg_ingest_job, args=(upload_id, admin_user_id, job_id), daemon=True)
            thread.start()
            ingest_result = {"job_started": True, "job_id": job_id}
        else:
            # Keep awaiting explicit approval by default.
            update_knowledge_upload_status(upload_id, "processing", error_message=None)

        log_audit_action(
            "upload_file_admin",
            admin_user_id,
            upload_id,
            {"auto_ingest": auto_ingest, "chunk_count": chunk_count, "filename": filename},
        )

        return {
            "upload_id": upload_id,
            "status": "uploaded",
            "awaiting_approval": not auto_ingest,
            "original_filename": filename,
            "stored_filename": safe_name,
            "chunk_count": chunk_count,
            "content_hash": content_hash,
            "ingest": ingest_result,
        }
    except HTTPException:
        raise
    except Exception as e:
        if upload_id is not None:
            try:
                update_knowledge_upload_status(upload_id, "failed", error_message=str(e))
            except Exception:
                pass
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/uploads/{upload_id}/reject")
async def reject_upload(upload_id: int, reason: str | None = None, admin_user_id: str | None = Depends(verify_admin_role)):
    try:
        update_knowledge_upload_status(upload_id, "failed", error_message=reason)
        log_audit_action("upload_rejected", admin_user_id, upload_id, {"reason": reason})
        return {"upload_id": upload_id, "status": "rejected"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/uploads")
async def list_uploads(page: int = 1, page_size: int = 50, status: str | None = None, filename_search: str | None = None, admin_user_id: str | None = Depends(verify_admin_role)):
    try:
        # Minimal listing via SQL to avoid adding ORM
        from mku_agents.tools.shared_tools import _connect_db

        offset = max(0, (page - 1) * page_size)
        params = []
        where_clauses = []
        if status:
            where_clauses.append("status = %s")
            params.append(status)
        if filename_search:
            where_clauses.append("original_filename ILIKE %s")
            params.append(f"%{filename_search}%")

        where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

        with _connect_db() as conn:
            ensure_knowledge_uploads_table(conn)
            cursor = conn.execute(
                f"SELECT id, original_filename, status, created_at FROM knowledge_uploads {where_sql} ORDER BY created_at DESC LIMIT %s OFFSET %s",
                tuple(params + [page_size, offset]),
            )
            rows = cursor.fetchall()

        items = [{"id": r[0], "original_filename": r[1], "status": r[2], "created_at": r[3]} for r in rows]
        return {"uploads": items}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/uploads/{upload_id}/rollback")
async def rollback_upload_endpoint(upload_id: int, admin_user_id: str | None = Depends(verify_admin_role)):
    try:
        from mku_agents.tools.shared_tools import rollback_upload

        result = rollback_upload(upload_id, admin_user_id)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/metrics-summary")
async def metrics_summary(upload_id: int | None = None, admin_user_id: str | None = Depends(verify_admin_role)):
    try:
        from mku_agents.tools.shared_tools import _connect_db

        with _connect_db() as conn:
            ensure_embedding_api_metrics_table(conn)
            query = "SELECT COUNT(*), SUM(batch_size), AVG(batch_size) FROM embedding_api_metrics"
            params = []
            if upload_id is not None:
                query += " WHERE upload_id = %s"
                params.append(upload_id)
            cursor = conn.execute(query, tuple(params) if params else None)
            row = cursor.fetchone()

        return {"total_batches": int(row[0] or 0), "sum_batch_size": int(row[1] or 0), "avg_batch_size": float(row[2] or 0.0)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/embedding-metrics")
async def embedding_metrics(upload_id: int | None = None, limit: int = 100, admin_user_id: str | None = Depends(verify_admin_role)):
    try:
        from mku_agents.tools.shared_tools import _connect_db

        with _connect_db() as conn:
            ensure_embedding_api_metrics_table(conn)
            cursor = conn.execute(
                "SELECT id, upload_id, batch_size, model, status, error_message, created_at FROM embedding_api_metrics"
                + (" WHERE upload_id = %s" if upload_id is not None else "")
                + " ORDER BY created_at DESC LIMIT %s",
                ((upload_id, limit) if upload_id is not None else (limit,)),
            )
            rows = cursor.fetchall()

        items = [
            {"id": r[0], "upload_id": r[1], "batch_size": r[2], "model": r[3], "status": r[4], "error_message": r[5], "created_at": r[6]}
            for r in rows
        ]
        return {"metrics": items}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/audit-logs")
async def audit_logs(upload_id: int | None = None, limit: int = 100, admin_user_id: str | None = Depends(verify_admin_role)):
    try:
        from mku_agents.tools.shared_tools import _connect_db

        with _connect_db() as conn:
            ensure_audit_logs_table(conn)
            cursor = conn.execute(
                "SELECT id, admin_user_id, action, upload_id, metadata, created_at FROM audit_logs"
                + (" WHERE upload_id = %s" if upload_id is not None else "")
                + " ORDER BY created_at DESC LIMIT %s",
                ((upload_id, limit) if upload_id is not None else (limit,)),
            )
            rows = cursor.fetchall()

        items = [
            {"id": r[0], "admin_user_id": r[1], "action": r[2], "upload_id": r[3], "metadata": r[4], "created_at": r[5]}
            for r in rows
        ]
        return {"audit_logs": items}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/alerts")
async def alert_events(limit: int = 20, admin_user_id: str | None = Depends(verify_admin_role)):
    try:
        from mku_agents.tools.shared_tools import _connect_db, ensure_alert_events_table

        with _connect_db() as conn:
            ensure_alert_events_table(conn)
            cursor = conn.execute(
                "SELECT id, event_type, severity, message, metadata, created_at FROM alert_events ORDER BY created_at DESC LIMIT %s",
                (limit,),
            )
            rows = cursor.fetchall()

        items = [
            {"id": r[0], "event_type": r[1], "severity": r[2], "message": r[3], "metadata": r[4], "created_at": r[5]}
            for r in rows
        ]
        return {"alerts": items}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get('/ingest/{job_id}')
async def ingest_job_status(job_id: int, admin_user_id: str | None = Depends(verify_admin_role)):
    try:
        job = get_ingestion_job(job_id)
        if not job:
            raise HTTPException(status_code=404, detail='Job not found')
        return job
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
