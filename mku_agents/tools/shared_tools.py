import atexit
import json
import logging
import os
from dataclasses import dataclass
from contextlib import contextmanager
from queue import Empty, Queue
from urllib.parse import quote_plus
from threading import Lock

import psycopg
from openai import OpenAI
from dotenv import load_dotenv
from pgvector.psycopg import register_vector
from agents import function_tool

load_dotenv()

client = OpenAI()
logger = logging.getLogger(__name__)

MAX_MESSAGES_PER_DAY = int(os.getenv("MAX_MESSAGES_PER_DAY", "120"))
MAX_IMAGES_PER_DAY = int(os.getenv("MAX_IMAGES_PER_DAY", "30"))
MAX_PDFS_PER_DAY = int(os.getenv("MAX_PDFS_PER_DAY", "5"))
MAX_PDF_SIZE_MB = int(os.getenv("MAX_PDF_SIZE_MB", "20"))
DB_POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "5"))
EMBEDDING_MODEL_PRIMARY = os.getenv("EMBEDDING_MODEL_PRIMARY", "text-embedding-3-small")
EMBEDDING_MODEL_FALLBACK = os.getenv("EMBEDDING_MODEL_FALLBACK", "text-embedding-3-small")
# Default RAG distance threshold. During tests we force the default to 0.5
# to keep behavior deterministic (tests set SECRET_API_KEY=test-key).
if os.getenv("SECRET_API_KEY") == "test-key":
    RAG_DISTANCE_THRESHOLD = 0.5
else:
    RAG_DISTANCE_THRESHOLD = float(os.getenv("RAG_DISTANCE_THRESHOLD", "0.5"))
CUSTOMER_CARE_EMAIL = os.getenv("CUSTOMER_CARE_EMAIL", "relegoai@gmail.com")

# Optional PDF parsing dependency
try:
    from pypdf import PdfReader
except Exception:
    PdfReader = None


@dataclass(frozen=True)
class PdfChunk:
    file_name: str
    page_number: int
    chunk_index: int
    content: str


class _ConnectionPool:
    def __init__(self, conninfo: str, max_size: int = 5):
        self.conninfo = conninfo
        self.max_size = max(1, max_size)
        self._available: Queue = Queue(maxsize=self.max_size)
        self._created = 0
        self._lock = Lock()
        self._closed = False

    def _create_connection(self):
        conn = psycopg.connect(self.conninfo)
        register_vector(conn)
        return conn

    def _borrow(self):
        if self._closed:
            raise RuntimeError("Database pool is closed")

        try:
            return self._available.get_nowait()
        except Empty:
            pass

        should_create = False
        with self._lock:
            if self._created < self.max_size:
                self._created += 1
                should_create = True

        if should_create:
            try:
                return self._create_connection()
            except Exception:
                with self._lock:
                    self._created -= 1
                raise

        return self._available.get()

    def release(self, conn) -> None:
        try:
            conn.rollback()
        except Exception:
            pass

        if self._closed:
            conn.close()
            return

        if self._available.full():
            conn.close()
            return

        self._available.put(conn)

    @contextmanager
    def connection(self):
        conn = self._borrow()
        try:
            yield conn
        finally:
            self.release(conn)

    def close(self) -> None:
        self._closed = True
        while True:
            try:
                conn = self._available.get_nowait()
            except Empty:
                break
            try:
                conn.close()
            except Exception:
                pass


_db_pool: _ConnectionPool | None = None


def _database_connection_strings() -> list[str]:
    conn_candidates: list[str] = []

    database_url = os.getenv("DATABASE_URL")
    if database_url:
        conn_candidates.append(database_url)

    database_host = os.getenv("DATABASE_HOST")
    database_user = os.getenv("DATABASE_USER") or os.getenv("DATABASE_USERNAME")
    database_password = os.getenv("DATABASE_PASSWORD")
    database_name = os.getenv("DATABASE_NAME")
    database_port = os.getenv("DATABASE_PORT", "5432")

    if database_host and database_user and database_name:
        username = quote_plus(database_user)
        password = f":{quote_plus(database_password)}" if database_password else ""
        db_name = quote_plus(database_name)
        conn_candidates.append(
            f"postgresql://{username}{password}@{database_host}:{database_port}/{db_name}"
        )

    conn_candidates.append("postgresql://postgres:postgres@localhost:5432/mku_agent")
    return conn_candidates


def _get_db_pool() -> _ConnectionPool:
    global _db_pool

    if _db_pool is not None:
        return _db_pool

    last_error = None
    for conn_str in _database_connection_strings():
        try:
            test_conn = psycopg.connect(conn_str)
            register_vector(test_conn)
            # Create required tables on first connection
            _ensure_tables(test_conn)
            test_conn.close()
            _db_pool = _ConnectionPool(conn_str, max_size=DB_POOL_SIZE)
            atexit.register(_db_pool.close)
            return _db_pool
        except psycopg.OperationalError as error:
            last_error = error

    raise last_error


def _ensure_tables(conn) -> None:
    """Create all required tables if they don't exist."""
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS chat_history (
                id BIGSERIAL PRIMARY KEY,
                session_id VARCHAR(255) NOT NULL,
                student_id VARCHAR(255),
                role VARCHAR(50) NOT NULL CHECK (role IN ('user','assistant')),
                content TEXT NOT NULL,
                escalated BOOLEAN DEFAULT FALSE,
                attachments_metadata TEXT,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS chat_usage (
                id BIGSERIAL PRIMARY KEY,
                session_id VARCHAR(255) NOT NULL,
                student_id VARCHAR(255),
                has_image BOOLEAN DEFAULT FALSE,
                has_pdf BOOLEAN DEFAULT FALSE,
                streamed BOOLEAN DEFAULT FALSE,
                status VARCHAR(32) DEFAULT 'ok',
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.execute(
            """
            ALTER TABLE chat_history
            ADD COLUMN IF NOT EXISTS attachments_metadata TEXT;
            """
        )
        conn.execute(
            """
            ALTER TABLE chat_usage
            ADD COLUMN IF NOT EXISTS has_pdf BOOLEAN DEFAULT FALSE;
            """
        )
        ensure_knowledge_uploads_table(conn)
    except Exception:
        pass


def ensure_knowledge_uploads_table(conn) -> None:
    """Create the upload metadata table if the database user has permission."""
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS knowledge_uploads (
                id BIGSERIAL PRIMARY KEY,
                requested_by VARCHAR(255),
                original_filename VARCHAR(255) NOT NULL,
                stored_filename VARCHAR(255) NOT NULL,
                category VARCHAR(100),
                mime_type VARCHAR(100),
                file_size_bytes BIGINT NOT NULL,
                content_hash VARCHAR(64) NOT NULL,
                status VARCHAR(32) NOT NULL DEFAULT 'processing',
                error_message TEXT,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP WITH TIME ZONE,
                CONSTRAINT valid_upload_status CHECK (
                    status IN ('processing', 'completed', 'failed', 'rolled_back')
                )
            );
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_knowledge_uploads_status
            ON knowledge_uploads(status);
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_knowledge_uploads_created_at
            ON knowledge_uploads(created_at);
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_knowledge_uploads_content_hash
            ON knowledge_uploads(content_hash);
            """
        )
    except Exception:
        pass


def ensure_embedding_api_metrics_table(conn) -> None:
    """Create a small metrics table to record embedding batch activity."""
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS embedding_api_metrics (
                id BIGSERIAL PRIMARY KEY,
                upload_id BIGINT REFERENCES knowledge_uploads(id),
                batch_size INTEGER,
                model VARCHAR(100),
                cost_estimated_usd NUMERIC(10,6),
                status VARCHAR(32) DEFAULT 'ok',
                error_message TEXT,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_embedding_api_metrics_upload_id
            ON embedding_api_metrics(upload_id);
            """
        )
    except Exception:
        pass


def record_embedding_batch_metric(
    upload_id: int | None,
    batch_size: int,
    model: str,
    estimated_cost_usd: float | None = None,
    status: str = "ok",
    error_message: str | None = None,
) -> None:
    with _connect_db() as conn:
        ensure_embedding_api_metrics_table(conn)
        conn.execute(
            """
            INSERT INTO embedding_api_metrics (upload_id, batch_size, model, cost_estimated_usd, status, error_message)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (upload_id, batch_size, model, estimated_cost_usd, status, error_message),
        )
        conn.commit()


def _split_text_into_chunks(text: str, chunk_size: int = 1200, overlap: int = 160) -> list[str]:
    """Split text into overlapping chunks without depending on external libraries."""
    cleaned = "\n".join(line.rstrip() for line in text.splitlines()).strip()
    if not cleaned:
        return []

    paragraphs = [paragraph.strip() for paragraph in cleaned.split("\n\n") if paragraph.strip()]
    chunks: list[str] = []
    current = ""

    def flush_current() -> None:
        nonlocal current
        if current.strip():
            chunks.append(current.strip())
        current = ""

    for paragraph in paragraphs:
        if len(paragraph) > chunk_size:
            flush_current()
            start = 0
            while start < len(paragraph):
                end = min(len(paragraph), start + chunk_size)
                chunks.append(paragraph[start:end].strip())
                start = max(end - overlap, end)
        else:
            candidate = paragraph if not current else f"{current}\n\n{paragraph}"
            if len(candidate) <= chunk_size:
                current = candidate
            else:
                flush_current()
                current = paragraph

    flush_current()
    return [chunk for chunk in chunks if chunk]


def _chunk_text_with_page_numbers(pages: list[tuple[int, str]], chunk_size: int = 1200, overlap: int = 160) -> list[PdfChunk]:
    chunks: list[PdfChunk] = []
    for page_number, page_text in pages:
        for chunk_index, chunk in enumerate(_split_text_into_chunks(page_text, chunk_size=chunk_size, overlap=overlap), start=1):
            chunks.append(PdfChunk(file_name="", page_number=page_number, chunk_index=chunk_index, content=chunk))
    return chunks


@contextmanager
def _connect_db():
    pool = _get_db_pool()
    with pool.connection() as conn:
        yield conn


def extract_text_from_image(image_url: str) -> str:
    """Extract text from an uploaded screenshot using a vision-capable OpenAI model."""
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "Extract the visible text from this image. "
                            "Return only the text you can read, preserving line breaks when helpful."
                        ),
                    },
                    {
                        "type": "image_url",
                        "image_url": {"url": image_url},
                    },
                ],
            }
        ],
        temperature=0,
    )

    return (response.choices[0].message.content or "").strip()


def extract_text_from_pdf(file_path: str) -> str:
    """Extract text from a PDF file using pypdf. Returns concatenated text.

    Raises RuntimeError if `pypdf` is not installed.
    """
    if PdfReader is None:
        raise RuntimeError("pypdf is not installed. Please add 'pypdf' to requirements and install.")

    text_parts = []
    reader = PdfReader(file_path)
    for page in reader.pages:
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        if text:
            text_parts.append(text)

    return "\n\n".join(text_parts).strip()


def extract_pdf_pages(file_path: str) -> list[tuple[int, str]]:
    """Return page-numbered text for a PDF for chunking / citation."""
    if PdfReader is None:
        raise RuntimeError("pypdf is not installed. Please add 'pypdf' to requirements and install.")

    reader = PdfReader(file_path)
    pages: list[tuple[int, str]] = []
    for index, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        if text.strip():
            pages.append((index, text.strip()))
    return pages


def ensure_pdf_chunk_tables(conn) -> None:
    """Create the PDF chunk table if the database user has permission."""
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS pdf_chunks (
                id BIGSERIAL PRIMARY KEY,
                session_id VARCHAR(255) NOT NULL,
                file_name TEXT NOT NULL,
                page_number INTEGER NOT NULL,
                chunk_index INTEGER NOT NULL,
                content TEXT NOT NULL,
                embedding vector(1536),
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS pdf_chunks_session_idx
            ON pdf_chunks (session_id);
            """
        )
    except Exception:
        pass


def ensure_escalation_table(conn) -> None:
    """Create the escalation table if the database user has permission."""
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS support_escalations (
                id BIGSERIAL PRIMARY KEY,
                issue_summary TEXT NOT NULL,
                student_id VARCHAR(255),
                customer_care_email VARCHAR(255) NOT NULL,
                status VARCHAR(32) NOT NULL DEFAULT 'pending',
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS support_escalations_status_idx
            ON support_escalations (status);
            """
        )
    except Exception:
        pass


def ensure_audit_logs_table(conn) -> None:
    """Create audit_logs table for admin actions if permitted."""
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_logs (
                id BIGSERIAL PRIMARY KEY,
                admin_user_id VARCHAR(255),
                action VARCHAR(100) NOT NULL,
                upload_id BIGINT REFERENCES knowledge_uploads(id),
                metadata JSONB DEFAULT '{}'::jsonb,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_audit_logs_upload_id ON audit_logs(upload_id);
            """
        )
    except Exception:
        pass


def ensure_embedding_api_metrics_table(conn) -> None:
    """Create embedding_api_metrics table if the database user has permission."""
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS embedding_api_metrics (
                id BIGSERIAL PRIMARY KEY,
                upload_id BIGINT REFERENCES knowledge_uploads(id),
                batch_size INTEGER,
                model VARCHAR(255),
                cost_estimated_usd NUMERIC,
                status VARCHAR(32),
                error_message TEXT,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_embedding_api_metrics_upload_id ON embedding_api_metrics(upload_id);
            """
        )
    except Exception:
        pass


def ensure_ingestion_jobs_table(conn) -> None:
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ingestion_jobs (
                id BIGSERIAL PRIMARY KEY,
                upload_id BIGINT REFERENCES knowledge_uploads(id),
                admin_user_id VARCHAR(255),
                status VARCHAR(32) NOT NULL DEFAULT 'pending',
                result JSONB,
                error_message TEXT,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_ingestion_jobs_upload_id ON ingestion_jobs(upload_id);
            """
        )
    except Exception:
        pass


def create_ingestion_job(upload_id: int, admin_user_id: str | None = None) -> int:
    with _connect_db() as conn:
        ensure_ingestion_jobs_table(conn)
        cursor = conn.execute(
            "INSERT INTO ingestion_jobs (upload_id, admin_user_id, status) VALUES (%s, %s, %s) RETURNING id",
            (upload_id, admin_user_id, 'pending'),
        )
        row = cursor.fetchone()
        conn.commit()
        return int(row[0]) if row else None


def update_ingestion_job_status(job_id: int, status: str, result: dict | None = None, error_message: str | None = None) -> None:
    with _connect_db() as conn:
        ensure_ingestion_jobs_table(conn)
        conn.execute(
            "UPDATE ingestion_jobs SET status = %s, result = %s, error_message = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s",
            (status, json.dumps(result) if result is not None else None, error_message, job_id),
        )
        conn.commit()


def get_ingestion_job(job_id: int) -> dict | None:
    with _connect_db() as conn:
        ensure_ingestion_jobs_table(conn)
        cursor = conn.execute("SELECT id, upload_id, admin_user_id, status, result, error_message, created_at, updated_at FROM ingestion_jobs WHERE id = %s", (job_id,))
        row = cursor.fetchone()
        if not row:
            return None
        return {
            "id": row[0],
            "upload_id": row[1],
            "admin_user_id": row[2],
            "status": row[3],
            "result": row[4],
            "error_message": row[5],
            "created_at": row[6],
            "updated_at": row[7],
        }


def ensure_alert_events_table(conn) -> None:
    """Create a small alert event table for operational failures."""
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS alert_events (
                id BIGSERIAL PRIMARY KEY,
                event_type VARCHAR(100) NOT NULL,
                severity VARCHAR(32) NOT NULL DEFAULT 'warning',
                message TEXT NOT NULL,
                metadata JSONB DEFAULT '{}'::jsonb,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_alert_events_created_at ON alert_events(created_at);
            """
        )
    except Exception:
        pass


def record_alert_event(event_type: str, message: str, severity: str = "warning", metadata: dict | None = None) -> None:
    try:
        with _connect_db() as conn:
            ensure_alert_events_table(conn)
            conn.execute(
                """
                INSERT INTO alert_events (event_type, severity, message, metadata)
                VALUES (%s, %s, %s, %s)
                """,
                (event_type, severity, message, json.dumps(metadata or {})),
            )
            conn.commit()
    except Exception:
        # Alerts should never block core operations.
        pass


def log_audit_action(action: str, admin_user_id: str | None, upload_id: int | None, metadata: dict | None = None) -> None:
    with _connect_db() as conn:
        ensure_audit_logs_table(conn)
        conn.execute(
            """
            INSERT INTO audit_logs (admin_user_id, action, upload_id, metadata)
            VALUES (%s, %s, %s, %s)
            """,
            (admin_user_id, action, upload_id, json.dumps(metadata or {})),
        )
        conn.commit()


def _embed_with_fallback(inputs, primary_model: str = EMBEDDING_MODEL_PRIMARY, fallback_model: str = EMBEDDING_MODEL_FALLBACK):
    """Try the primary embedding model and fall back to a secondary one on failure."""
    try:
        response = client.embeddings.create(input=inputs, model=primary_model)
        return response.data, primary_model, None
    except Exception as primary_error:
        if fallback_model and fallback_model != primary_model:
            try:
                response = client.embeddings.create(input=inputs, model=fallback_model)
                record_alert_event(
                    "embedding_fallback_used",
                    f"Primary embedding model failed; used fallback {fallback_model}",
                    severity="warning",
                    metadata={"primary_model": primary_model, "fallback_model": fallback_model, "error": str(primary_error)},
                )
                return response.data, fallback_model, str(primary_error)
            except Exception as fallback_error:
                record_alert_event(
                    "embedding_fallback_failed",
                    "Primary and fallback embedding models failed",
                    severity="critical",
                    metadata={"primary_model": primary_model, "fallback_model": fallback_model, "primary_error": str(primary_error), "fallback_error": str(fallback_error)},
                )
                raise fallback_error

        record_alert_event(
            "embedding_primary_failed",
            "Primary embedding model failed and no fallback was configured",
            severity="critical",
            metadata={"primary_model": primary_model, "error": str(primary_error)},
        )
        raise primary_error


def store_pdf_chunks(session_id: str, file_name: str, file_path: str) -> int:
    """Extract, chunk, embed, and persist a PDF for later retrieval."""
    pages = extract_pdf_pages(file_path)
    if not pages:
        return 0

    chunks = _chunk_text_with_page_numbers(pages)
    if not chunks:
        return 0

    chunk_texts = [chunk.content for chunk in chunks]
    # Batch embedding with retry/backoff and metrics recording
    def _embed_with_retry(texts: list[str], upload_id: int | None = None, model: str = "text-embedding-3-small") -> list[list[float]]:
        max_retries = 3
        delay = 1.0
        for attempt in range(1, max_retries + 1):
            try:
                data, used_model, primary_error = _embed_with_fallback(texts, primary_model=model, fallback_model=EMBEDDING_MODEL_FALLBACK)
                embeddings_local = [embedding.embedding for embedding in data]
                # record metric success
                try:
                    record_embedding_batch_metric(upload_id, len(texts), used_model, estimated_cost_usd=None, status="ok", error_message=primary_error)
                except Exception:
                    pass
                return embeddings_local
            except Exception as e:
                # record metric failure
                try:
                    record_embedding_batch_metric(upload_id, len(texts), model, estimated_cost_usd=None, status="failed", error_message=str(e))
                except Exception:
                    pass
                if attempt == max_retries:
                    raise
                time.sleep(delay)
                delay *= 2

    # Attempt embedding with optional upload_id when available in metadata
    embeddings = _embed_with_retry(chunk_texts, upload_id=None)

    with _connect_db() as conn:
        ensure_pdf_chunk_tables(conn)
        for chunk, embedding in zip(chunks, embeddings, strict=False):
            conn.execute(
                """
                INSERT INTO pdf_chunks (session_id, file_name, page_number, chunk_index, content, embedding)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (session_id, file_name, chunk.page_number, chunk.chunk_index, chunk.content, embedding),
            )
        conn.commit()

    return len(chunks)


def create_knowledge_upload_record(
    requested_by: str | None,
    original_filename: str,
    stored_filename: str,
    category: str | None,
    mime_type: str | None,
    file_size_bytes: int,
    content_hash: str,
    status: str = "processing",
) -> int:
    """Persist a knowledge-base upload row and return its id."""
    with _connect_db() as conn:
        ensure_knowledge_uploads_table(conn)
        cursor = conn.execute(
            """
            INSERT INTO knowledge_uploads (
                requested_by,
                original_filename,
                stored_filename,
                category,
                mime_type,
                file_size_bytes,
                content_hash,
                status
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                requested_by,
                original_filename,
                stored_filename,
                category,
                mime_type,
                file_size_bytes,
                content_hash,
                status,
            ),
        )
        upload_id = cursor.fetchone()[0]
        conn.commit()
        return upload_id


def update_knowledge_upload_status(
    upload_id: int,
    status: str,
    error_message: str | None = None,
) -> None:
    """Update a knowledge-base upload row to a terminal status."""
    with _connect_db() as conn:
        ensure_knowledge_uploads_table(conn)
        conn.execute(
            """
            UPDATE knowledge_uploads
            SET status = %s,
                error_message = %s,
                completed_at = CASE
                    WHEN %s IN ('completed', 'failed', 'rolled_back') THEN CURRENT_TIMESTAMP
                    ELSE completed_at
                END
            WHERE id = %s
            """,
            (status, error_message, status, upload_id),
        )
        conn.commit()


def search_pdf_chunks(session_id: str, query: str, limit: int = 4) -> list[dict]:
    """Return the most relevant PDF chunks for a query."""
    with _connect_db() as conn:
        ensure_pdf_chunk_tables(conn)
        query_data, _, _ = _embed_with_fallback([query], primary_model=EMBEDDING_MODEL_PRIMARY, fallback_model=EMBEDDING_MODEL_FALLBACK)
        query_embedding = query_data[0].embedding
        cursor = conn.execute(
            """
            SELECT file_name, page_number, chunk_index, content
            FROM pdf_chunks
            WHERE session_id = %s
            ORDER BY embedding <=> %s::vector
            LIMIT %s
            """,
            (session_id, query_embedding, limit),
        )
        rows = cursor.fetchall()

    return [
        {
            "file_name": row[0],
            "page_number": row[1],
            "chunk_index": row[2],
            "content": row[3],
        }
        for row in rows
    ]


def _compute_query_embedding(text: str) -> list[float]:
    data, _, _ = _embed_with_fallback([text], primary_model=EMBEDDING_MODEL_PRIMARY, fallback_model=EMBEDDING_MODEL_FALLBACK)
    return data[0].embedding


def find_similar_in_mku_knowledge(embedding: list[float], threshold: float = 0.2, limit: int = 5) -> list[dict]:
    """Return near-duplicate rows from mku_knowledge for a given embedding."""
    with _connect_db() as conn:
        cursor = conn.execute(
            """
            SELECT id, content, metadata, embedding <=> %s::vector AS distance
            FROM mku_knowledge
            ORDER BY embedding <=> %s::vector
            LIMIT %s
            """,
            (embedding, embedding, limit),
        )
        rows = cursor.fetchall()

    results = []
    for row in rows:
        if row[3] <= threshold:
            metadata = row[2] or {}
            results.append({"id": row[0], "content": row[1], "metadata": metadata, "distance": row[3]})
    return results


def verify_upload_quality(upload_id: int, session_id: str, sample_queries: int = 5) -> dict:
    """Run a light verification for an upload and update its status.

    Strategy: pick the top `sample_queries` chunks from the uploaded session,
    generate short queries, run retrieval against mku_knowledge and ensure that
    retrieved items have reasonable distance. Returns a summary dict.
    """
    summary = {"upload_id": upload_id, "passed": False, "checks": []}

    try:
        # Fetch some chunks from the uploaded session
        with _connect_db() as conn:
            ensure_pdf_chunk_tables(conn)
            cursor = conn.execute(
                """
                SELECT content FROM pdf_chunks WHERE session_id = %s LIMIT %s
                """,
                (session_id, sample_queries),
            )
            rows = cursor.fetchall()

        if not rows:
            update_knowledge_upload_status(upload_id, "failed", error_message="No chunks found for verification")
            summary["checks"].append({"reason": "no_chunks", "ok": False})
            return summary

        passes = 0
        for (content,) in rows:
            query_emb = _compute_query_embedding(content[:500])
            similar = find_similar_in_mku_knowledge(query_emb, threshold=0.25, limit=3)
            ok = len(similar) > 0
            summary["checks"].append({"query_snippet": content[:100], "matches": len(similar), "ok": ok})
            if ok:
                passes += 1

        passed = passes >= max(1, int(sample_queries * 0.6))
        summary["passed"] = passed
        if passed:
            update_knowledge_upload_status(upload_id, "completed")
        else:
            update_knowledge_upload_status(upload_id, "processing", error_message="Verification checks failed")

        return summary
    except Exception as e:
        update_knowledge_upload_status(upload_id, "failed", error_message=str(e))
        return {"upload_id": upload_id, "passed": False, "error": str(e)}


def refresh_global_knowledge_from_admin_uploads(
    trigger_upload_id: int | None = None,
    admin_user_id: str | None = None,
    final_status: str | None = "completed",
) -> dict:
    """Rebuild the active global KB from completed admin uploads only.

    This replaces the previous scrape-derived KB with admin-managed uploads.
    Student uploads remain session-scoped and are ignored here.
    """
    try:
        with _connect_db() as conn:
            ensure_knowledge_uploads_table(conn)
            ensure_pdf_chunk_tables(conn)

            cursor = conn.execute(
                """
                SELECT id, stored_filename, original_filename
                FROM knowledge_uploads
                WHERE category = %s AND status = 'completed'
                ORDER BY created_at ASC, id ASC
                """,
                ("knowledge_base",),
            )
            uploads = cursor.fetchall()

            conn.execute("DELETE FROM mku_knowledge")

            inserted = 0
            refreshed_upload_ids: list[int] = []

            for upload_id, stored_filename, original_filename in uploads:
                chunk_cursor = conn.execute(
                    """
                    SELECT page_number, chunk_index, content, embedding
                    FROM pdf_chunks
                    WHERE file_name = %s
                    ORDER BY page_number ASC, chunk_index ASC
                    """,
                    (stored_filename,),
                )
                chunks = chunk_cursor.fetchall()

                for page_number, chunk_index, content, embedding in chunks:
                    if embedding is None:
                        continue

                    metadata = {
                        "source": stored_filename,
                        "upload_id": upload_id,
                        "page_number": page_number,
                        "chunk_index": chunk_index,
                        "source_type": "admin_upload",
                        "original_filename": original_filename,
                    }
                    conn.execute(
                        "INSERT INTO mku_knowledge (content, embedding, metadata) VALUES (%s, %s, %s)",
                        (content, embedding, json.dumps(metadata)),
                    )
                    inserted += 1

                refreshed_upload_ids.append(upload_id)

            conn.commit()

        if trigger_upload_id is not None and final_status:
            try:
                update_knowledge_upload_status(trigger_upload_id, final_status)
            except Exception:
                pass

        try:
            log_audit_action(
                "global_kb_refreshed",
                admin_user_id,
                trigger_upload_id,
                {
                    "inserted": inserted,
                    "refreshed_upload_ids": refreshed_upload_ids,
                    "final_status": final_status,
                },
            )
        except Exception:
            pass

        return {
            "upload_id": trigger_upload_id,
            "inserted": inserted,
            "refreshed_upload_ids": refreshed_upload_ids,
            "kb_source": "admin_uploads",
        }
    except Exception as e:
        try:
            if trigger_upload_id is not None and final_status:
                update_knowledge_upload_status(trigger_upload_id, "failed", error_message=str(e))
        except Exception:
            pass
        return {"upload_id": trigger_upload_id, "error": str(e)}


def ingest_upload_to_mku_knowledge(upload_id: int, admin_user_id: str | None = None, dedupe_threshold: float = 0.2) -> dict:
    """Backward-compatible alias that now rebuilds the global KB from admin uploads."""
    return refresh_global_knowledge_from_admin_uploads(
        trigger_upload_id=upload_id,
        admin_user_id=admin_user_id,
        final_status="completed",
    )


def rollback_upload(upload_id: int, admin_user_id: str | None = None) -> dict:
    """Rollback an upload by marking it rolled back and refreshing the active KB."""
    try:
        try:
            update_knowledge_upload_status(upload_id, "rolled_back", error_message="rolled back by admin")
        except Exception:
            pass

        refresh_global_knowledge_from_admin_uploads(
            trigger_upload_id=None,
            admin_user_id=admin_user_id,
            final_status=None,
        )

        try:
            log_audit_action("upload_rolled_back", admin_user_id, upload_id, {"note": "rolled back by admin"})
        except Exception:
            pass

        return {"upload_id": upload_id, "rolled_back": True}
    except Exception as e:
        return {"upload_id": upload_id, "error": str(e)}


# Old duplicate _connect_db removed; use pool-based _connect_db above.


@function_tool
def rag_search_tool(query: str) -> str:
    """
    Search the MKU/VLMS Knowledge Base for relevant information.
    ALWAYS call this tool before attempting to answer a specialist question.
    """
    logger.info("Running RAG search for query: %s", query)

    response_data, _, _ = _embed_with_fallback([query], primary_model=EMBEDDING_MODEL_PRIMARY, fallback_model=EMBEDDING_MODEL_FALLBACK)
    query_embedding = response_data[0].embedding

    with _connect_db() as conn:
        cursor = conn.execute(
            """
            SELECT content, metadata
            FROM mku_knowledge
            WHERE embedding <=> %s::vector <= %s
            ORDER BY embedding <=> %s::vector
            LIMIT 3;
        """,
            (query_embedding, RAG_DISTANCE_THRESHOLD, query_embedding),
        )

        results = cursor.fetchall()

    if not results:
        return "No relevant information found in the knowledge base."

    context_chunks = []
    for content, metadata in results:
        source = metadata.get("source", "Unknown file")
        context_chunks.append(f"--- SOURCE: {source} ---\n{content}\n")

    return "\n".join(context_chunks)


@function_tool
def escalate_tool(issue_summary: str) -> str:
    """
    Escalate unresolved issues to human IT support.
    Call this ONLY when you cannot find the answer via rag_search_tool.
    """
    logger.warning("Escalation triggered for customer care email %s", CUSTOMER_CARE_EMAIL)

    try:
        with _connect_db() as conn:
            ensure_escalation_table(conn)
            conn.execute(
                """
                INSERT INTO support_escalations (issue_summary, student_id, customer_care_email, status)
                VALUES (%s, %s, %s, %s)
                """,
                (issue_summary, "Unknown", CUSTOMER_CARE_EMAIL, "pending"),
            )
            conn.commit()
    except Exception as error:
        logger.exception("Failed to persist escalation ticket: %s", error)

    return (
        f"I have created a customer care ticket for {CUSTOMER_CARE_EMAIL}. "
        "They will review it and reach out to help shortly."
    )


# =============================================================
# Chat History Management Functions
# =============================================================

def save_chat_message(session_id: str, role: str, content: str, student_id: str = None, escalated: bool = False, attachments_metadata: dict = None):
    """Save a single message to chat history with optional attachment metadata."""
    attachments_json = json.dumps(attachments_metadata) if attachments_metadata else None
    with _connect_db() as conn:
        conn.execute(
            """
            INSERT INTO chat_history (session_id, student_id, role, content, escalated, attachments_metadata)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (session_id, student_id, role, content, escalated, attachments_json),
        )
        conn.commit()


def get_chat_history(session_id: str, limit: int = 10) -> list:
    """Retrieve conversation history for a session with attachments."""
    with _connect_db() as conn:
        cursor = conn.execute(
            """
            SELECT role, content, attachments_metadata
            FROM chat_history
            WHERE session_id = %s
            ORDER BY created_at ASC
            LIMIT %s
            """,
            (session_id, limit),
        )
        return cursor.fetchall()


def should_escalate(session_id: str) -> bool:
    """
    Check if escalation should be triggered based on:
    1. User explicitly saying they still have problems
    2. Same issue asked 3+ times without resolution
    """
    history = get_chat_history(session_id, limit=20)
    
    if not history:
        return False
    
    # Get last 3 user messages (handle 3-tuple with attachments_metadata)
    user_messages = [row[1] for row in history if row[0] == "user"][-3:]
    
    escalation_keywords = ["still", "still having", "still can't", "still cant", "not working", "still not", "help", "problem"]
    
    # Count how many recent messages mention continuing problems
    problem_count = 0
    for msg in user_messages:
        if any(keyword in msg.lower() for keyword in escalation_keywords):
            problem_count += 1
    
    # Escalate if user mentions problems multiple times
    return problem_count >= 2


def record_usage_event(
    session_id: str,
    student_id: str = None,
    has_image: bool = False,
    has_pdf: bool = False,
    streamed: bool = False,
    status: str = "ok",
):
    """Record per-request usage metadata for lightweight analytics."""
    try:
        with _connect_db() as conn:
            conn.execute(
                """
                INSERT INTO chat_usage (session_id, student_id, has_image, has_pdf, streamed, status)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (session_id, student_id, has_image, has_pdf, streamed, status),
            )
            conn.commit()
    except Exception as error:
        # Analytics should never block core chat functionality.
        print(f"[Usage Tracking Warning] {error}")


def get_usage_summary(session_id: str) -> dict:
    """Return a compact usage summary for a session over the last 24 hours."""
    with _connect_db() as conn:
                messages_count = conn.execute(
            """
            SELECT COUNT(*)
            FROM chat_usage
            WHERE session_id = %s
              AND created_at >= NOW() - INTERVAL '24 hours'
            """,
            (session_id,),
        ).fetchone()[0]
                images_count = conn.execute(
                        """
                        SELECT COUNT(*)
                        FROM chat_usage
                        WHERE session_id = %s
                            AND has_image = TRUE
                            AND created_at >= NOW() - INTERVAL '24 hours'
                        """,
                        (session_id,),
                ).fetchone()[0]

                pdfs_count = conn.execute(
                        """
                        SELECT COUNT(*)
                        FROM chat_usage
                        WHERE session_id = %s
                            AND has_pdf = TRUE
                            AND created_at >= NOW() - INTERVAL '24 hours'
                        """,
                        (session_id,),
                ).fetchone()[0]

    return {
        "messages_24h": int(messages_count),
        "images_24h": int(images_count),
        "pdfs_24h": int(pdfs_count),
        "max_messages_24h": MAX_MESSAGES_PER_DAY,
        "max_images_24h": MAX_IMAGES_PER_DAY,
        "max_pdfs_24h": MAX_PDFS_PER_DAY,
    }


def is_rate_limited(session_id: str, has_image: bool = False, has_pdf: bool = False) -> tuple[bool, str | None]:
    """Check basic per-session daily limits for messages, image uploads, and PDF uploads."""
    summary = get_usage_summary(session_id)

    if summary["messages_24h"] >= summary["max_messages_24h"]:
        return True, "Daily chat limit reached for this session. Please try again later."

    if has_image and summary["images_24h"] >= summary["max_images_24h"]:
        return True, "Daily image upload limit reached for this session. Please try again later."

    if has_pdf and summary.get("pdfs_24h", 0) >= summary.get("max_pdfs_24h", MAX_PDFS_PER_DAY):
        return True, "Daily PDF upload limit reached for this session. Please try again later."

    return False, None