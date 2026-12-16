-- Enable pgvector for storing code embeddings.
CREATE SCHEMA IF NOT EXISTS extensions;

CREATE EXTENSION IF NOT EXISTS vector
WITH SCHEMA extensions;

CREATE TABLE IF NOT EXISTS public.code_embeddings (
    id TEXT PRIMARY KEY,
    repository_id TEXT NOT NULL,
    chunk_id TEXT NOT NULL,
    content TEXT NOT NULL,
    file_path TEXT NOT NULL,
    start_line INTEGER NOT NULL,
    end_line INTEGER NOT NULL,
    embedding extensions.vector(768) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT unique_repository_chunk
        UNIQUE (repository_id, chunk_id),

    CONSTRAINT valid_line_range
        CHECK (start_line > 0 AND end_line >= start_line)
);

CREATE INDEX IF NOT EXISTS idx_code_embeddings_repository
ON public.code_embeddings (repository_id);

ALTER TABLE public.code_embeddings
ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.code_embeddings
FROM anon, authenticated;
