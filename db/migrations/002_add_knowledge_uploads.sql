-- Phase 1: knowledge-base upload metadata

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
    CONSTRAINT valid_upload_status CHECK (status IN ('processing', 'completed', 'failed'))
);

CREATE INDEX IF NOT EXISTS idx_knowledge_uploads_status ON knowledge_uploads(status);
CREATE INDEX IF NOT EXISTS idx_knowledge_uploads_created_at ON knowledge_uploads(created_at);
CREATE INDEX IF NOT EXISTS idx_knowledge_uploads_content_hash ON knowledge_uploads(content_hash);