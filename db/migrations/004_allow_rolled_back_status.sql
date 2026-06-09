-- Add 'rolled_back' to knowledge_uploads.status CHECK constraint
BEGIN;

ALTER TABLE knowledge_uploads DROP CONSTRAINT IF EXISTS valid_upload_status;

ALTER TABLE knowledge_uploads ADD CONSTRAINT valid_upload_status CHECK (status IN ('processing', 'completed', 'failed', 'rolled_back'));

COMMIT;
