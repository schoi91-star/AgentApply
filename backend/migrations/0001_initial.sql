-- AgentApply v1 initial schema.
-- Run in the Supabase SQL editor (or via supabase CLI).
-- Safe to re-run: uses IF NOT EXISTS / conditional DO blocks.

create extension if not exists "pgcrypto";

-- ---------------------------------------------------------------------------
-- resumes : parsed resume JSON + metadata
-- ---------------------------------------------------------------------------
create table if not exists public.resumes (
    id uuid primary key default gen_random_uuid(),
    owner text,                                -- optional user identifier (email, auth sub, etc.)
    json jsonb not null,                       -- full structured resume (see PROJECT_CLAUDE.md schema)
    source_file text,                          -- original filename
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create index if not exists resumes_owner_idx on public.resumes(owner);
create index if not exists resumes_created_at_idx on public.resumes(created_at desc);

-- ---------------------------------------------------------------------------
-- jds : pasted job descriptions + structured analysis
-- ---------------------------------------------------------------------------
create table if not exists public.jds (
    id uuid primary key default gen_random_uuid(),
    raw_text text not null,
    structured jsonb not null,                 -- required_skills, responsibilities, seniority, etc.
    created_at timestamptz not null default now()
);

create index if not exists jds_created_at_idx on public.jds(created_at desc);

-- ---------------------------------------------------------------------------
-- matches : scored resume x JD comparison
-- ---------------------------------------------------------------------------
create table if not exists public.matches (
    id uuid primary key default gen_random_uuid(),
    resume_id uuid not null references public.resumes(id) on delete cascade,
    jd_id uuid not null references public.jds(id) on delete cascade,
    score numeric(5,2) not null,               -- 0.00 - 100.00
    dimensions jsonb not null,                 -- per-dimension breakdown
    created_at timestamptz not null default now()
);

create index if not exists matches_resume_idx on public.matches(resume_id);
create index if not exists matches_jd_idx on public.matches(jd_id);
create index if not exists matches_created_at_idx on public.matches(created_at desc);

-- ---------------------------------------------------------------------------
-- rewrites : per-bullet suggestions + user decision history
-- ---------------------------------------------------------------------------
do $$
begin
    if not exists (select 1 from pg_type where typname = 'rewrite_status') then
        create type public.rewrite_status as enum ('pending', 'accepted', 'rejected', 'edited');
    end if;
end$$;

create table if not exists public.rewrites (
    id uuid primary key default gen_random_uuid(),
    match_id uuid not null references public.matches(id) on delete cascade,
    bullet_id text not null,                   -- stable id from resume JSON (e.g., exp_001_b1)
    original_text text not null,
    suggested_text text not null,
    rationale text,
    impact text,                               -- 'high' | 'medium' | 'low'
    status public.rewrite_status not null default 'pending',
    final_text text,                           -- populated on 'edited' or 'accepted'
    created_at timestamptz not null default now(),
    decided_at timestamptz
);

create index if not exists rewrites_match_idx on public.rewrites(match_id);
create index if not exists rewrites_status_idx on public.rewrites(status);
