-- Migration: Add attachments_metadata column to chat_history
-- This allows storing PDF and image attachment metadata with messages
-- Timestamp: 2026-05-14

ALTER TABLE chat_history 
ADD COLUMN IF NOT EXISTS attachments_metadata JSONB DEFAULT NULL;

-- Optional: Create index for attachment queries if needed later
-- CREATE INDEX chat_history_attachments_idx ON chat_history USING GIN(attachments_metadata);
