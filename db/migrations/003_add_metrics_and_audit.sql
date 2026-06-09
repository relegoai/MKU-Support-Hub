-- Migration: Add embedding_api_metrics and audit_logs tables
-- Timestamp: 2026-05-21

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

CREATE INDEX IF NOT EXISTS idx_embedding_api_metrics_upload_id ON embedding_api_metrics(upload_id);

CREATE TABLE IF NOT EXISTS audit_logs (
    id BIGSERIAL PRIMARY KEY,
    admin_user_id VARCHAR(255),
    action VARCHAR(100) NOT NULL,
    upload_id BIGINT REFERENCES knowledge_uploads(id),
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_audit_logs_upload_id ON audit_logs(upload_id);
