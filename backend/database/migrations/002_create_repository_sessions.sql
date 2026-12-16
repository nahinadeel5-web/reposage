-- Persistent repository sessions for Supabase deployments.
CREATE TABLE IF NOT EXISTS public.repository_sessions (
    repository_id TEXT PRIMARY KEY,
    repository_url TEXT NOT NULL,
    owner TEXT NOT NULL,
    repository TEXT NOT NULL,
    local_path TEXT,
    metadata JSONB,
    analysis JSONB,
    embedding_count INTEGER NOT NULL DEFAULT 0 CHECK (embedding_count >= 0),
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'cloning', 'analyzing', 'indexing', 'ready', 'failed')),
    error TEXT,
    created_at DOUBLE PRECISION NOT NULL,
    updated_at DOUBLE PRECISION NOT NULL,
    expires_at DOUBLE PRECISION NOT NULL,
    CHECK (expires_at > created_at)
);

CREATE INDEX IF NOT EXISTS idx_repository_sessions_expiry
ON public.repository_sessions (expires_at);

CREATE INDEX IF NOT EXISTS idx_repository_sessions_status_expiry
ON public.repository_sessions (status, expires_at);

ALTER TABLE public.repository_sessions ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.repository_sessions FROM anon, authenticated;
