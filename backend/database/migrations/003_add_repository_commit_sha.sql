-- Pin each imported session to the exact Git commit that was analyzed.
ALTER TABLE public.repository_sessions
ADD COLUMN IF NOT EXISTS commit_sha TEXT;

ALTER TABLE public.repository_sessions
ADD CONSTRAINT repository_sessions_commit_sha_format
CHECK (commit_sha IS NULL OR commit_sha ~ '^[0-9a-f]{40}$');
