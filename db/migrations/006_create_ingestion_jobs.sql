-- Create ingestion_jobs table to track background ingestion jobs
BEGIN;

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

CREATE INDEX IF NOT EXISTS idx_ingestion_jobs_upload_id ON ingestion_jobs(upload_id);

COMMIT;
