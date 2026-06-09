-- Enable pgvector
CREATE EXTENSION IF NOT EXISTS vector;

-- Create the primary knowledge table
CREATE TABLE IF NOT EXISTS mku_knowledge (
    id BIGSERIAL PRIMARY KEY,
    content TEXT NOT NULL,
    embedding VECTOR(1536) NOT NULL,  -- 1536 is the dimension for text-embedding-3-small
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Create HNSW index for ultra-fast Approximate Nearest Neighbor (ANN) search
CREATE INDEX ON mku_knowledge USING hnsw (embedding vector_cosine_ops);

-- Upload metadata for knowledge-base intake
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
    CONSTRAINT valid_upload_status CHECK (status IN ('processing', 'completed', 'failed', 'rolled_back'))
);

CREATE INDEX IF NOT EXISTS idx_knowledge_uploads_status ON knowledge_uploads(status);
CREATE INDEX IF NOT EXISTS idx_knowledge_uploads_created_at ON knowledge_uploads(created_at);
CREATE INDEX IF NOT EXISTS idx_knowledge_uploads_content_hash ON knowledge_uploads(content_hash);

-- Chat conversation history table
CREATE TABLE IF NOT EXISTS chat_history (
    id BIGSERIAL PRIMARY KEY,
    session_id VARCHAR(255) NOT NULL,
    student_id VARCHAR(255),
    role VARCHAR(50) NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    escalated BOOLEAN DEFAULT FALSE,
    attachments_metadata JSONB DEFAULT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX ON chat_history(session_id);
CREATE INDEX ON chat_history(student_id);
CREATE INDEX ON chat_history(created_at);