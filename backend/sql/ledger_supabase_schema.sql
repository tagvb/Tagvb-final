-- =============================================================================
-- TAG-VB Dedicated Blockchain Audit Ledger Schema (SECOND Supabase Project)
-- Run this script manually in the SQL Editor of the NEW Supabase project.
-- Do NOT run this on the primary application Supabase database.
-- =============================================================================

CREATE TABLE IF NOT EXISTS public.blocks (
    block_index BIGINT PRIMARY KEY,
    timestamp TIMESTAMPTZ NOT NULL,
    data JSONB NOT NULL,
    previous_hash TEXT NOT NULL,
    nonce BIGINT NOT NULL,
    hash TEXT NOT NULL
);

-- Fast lookups for latest block & idempotent optimization_run_id checks
CREATE INDEX IF NOT EXISTS idx_blocks_timestamp
    ON public.blocks (timestamp DESC);

CREATE UNIQUE INDEX IF NOT EXISTS idx_blocks_unique_optimization_run_id
    ON public.blocks ((data ->> 'optimization_run_id'))
    WHERE (data ? 'optimization_run_id');

-- Enable Row Level Security
ALTER TABLE public.blocks ENABLE ROW LEVEL SECURITY;

-- Allow only backend service_role to SELECT and INSERT (no UPDATE/DELETE policies)
DROP POLICY IF EXISTS "service_role_select_blocks" ON public.blocks;
CREATE POLICY "service_role_select_blocks"
    ON public.blocks
    FOR SELECT
    TO service_role
    USING (true);

DROP POLICY IF EXISTS "service_role_insert_blocks" ON public.blocks;
CREATE POLICY "service_role_insert_blocks"
    ON public.blocks
    FOR INSERT
    TO service_role
    WITH CHECK (true);

-- Explicitly revoke UPDATE and DELETE privileges from client & public roles
REVOKE ALL ON TABLE public.blocks FROM PUBLIC, anon, authenticated;
REVOKE UPDATE, DELETE, TRUNCATE ON TABLE public.blocks FROM service_role;
GRANT SELECT, INSERT ON TABLE public.blocks TO service_role;

-- Database-level immutability trigger (cannot be bypassed even by service_role)
CREATE OR REPLACE FUNCTION public.prevent_block_modification()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'TAG-VB blockchain ledger is append-only: % on public.blocks is forbidden.', TG_OP;
END;
$$;

DROP TRIGGER IF EXISTS trg_blocks_prevent_update ON public.blocks;
CREATE TRIGGER trg_blocks_prevent_update
    BEFORE UPDATE ON public.blocks
    FOR EACH ROW
    EXECUTE FUNCTION public.prevent_block_modification();

DROP TRIGGER IF EXISTS trg_blocks_prevent_delete ON public.blocks;
CREATE TRIGGER trg_blocks_prevent_delete
    BEFORE DELETE ON public.blocks
    FOR EACH ROW
    EXECUTE FUNCTION public.prevent_block_modification();
