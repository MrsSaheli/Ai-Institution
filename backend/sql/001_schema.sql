-- Adamas University AI Admission Counsellor — Supabase schema
-- Run in the Supabase SQL editor (or `psql $DATABASE_URL -f sql/001_schema.sql`), then 002_seed.sql.
-- The backend uses the service-role key (server side only). RLS is enabled with no public policies,
-- so the anon key cannot read student data.

create extension if not exists pgcrypto;

-- ---------- Knowledge (verified, source-tracked) ----------
create table if not exists courses (
  id text primary key,
  name text not null,
  school text not null,
  school_code text,
  department text,
  level text not null,                 -- UG | PG | Diploma | PG Diploma
  duration_years numeric not null,
  interest_tags jsonb default '[]',
  career_paths jsonb default '[]',      -- general guidance, not a university claim
  fee_first_sem integer,                -- official "1st Sem Fees 2026"
  fee_total integer,                    -- official "Total Fees 2026"
  fee_source text,
  lateral_entry boolean default false,
  notes text,
  source text,
  verified_on date,
  created_at timestamptz default now()
);

create table if not exists eligibility_rules (
  id text primary key,                  -- = course id
  course_id text references courses(id) on delete cascade,
  published boolean not null,
  official_text text,
  rule jsonb not null,                  -- structured: min_12, min_ug, subject_options, entrance_any, ...
  interpreted boolean default false,    -- true when official wording is ambiguous
  source_url text,
  verified_on date,
  created_at timestamptz default now()
);

create table if not exists knowledge_base (
  id text primary key,
  category text not null,
  information text not null,
  verification_status text not null check (verification_status in ('verified','official_no_detail','secondary','general_guidance','unknown')),
  source text,
  source_url text,
  last_verified date,
  confidence numeric,
  created_at timestamptz default now()
);

create table if not exists knowledge_verification (
  id text primary key default gen_random_uuid()::text,
  item_type text not null,              -- course | eligibility | fee | knowledge | scholarship_policy
  item_id text not null,
  source_url text,
  verified_on date,
  status text,
  notes text,
  created_at timestamptz default now()
);

-- ---------- Conversations & students ----------
create table if not exists conversations (
  id text primary key,
  channel text,                         -- text | voice
  vapi_call_id text,
  current_agent text,                   -- primary | specialist
  status text,                          -- active | completed
  started_at timestamptz,
  ended_at timestamptz,
  transcript jsonb default '[]',
  profile jsonb default '{}',
  transferred boolean default false,
  turns integer default 0,
  courses jsonb default '[]',
  outcome text,
  created_at timestamptz default now()
);
create index if not exists conversations_vapi_idx on conversations(vapi_call_id);

create table if not exists student_profiles (
  id text primary key,
  session_id text,
  profile jsonb default '{}',
  updated_at timestamptz,
  created_at timestamptz default now()
);

create table if not exists leads (
  id text primary key,
  session_id text,
  name text,
  user_type text,
  qualification text,
  marks_12 numeric,
  marks_ug numeric,
  interests jsonb default '[]',
  courses jsonb default '[]',
  stage text,
  channel text,
  created_at timestamptz default now()
);

create table if not exists transfer_events (
  id text primary key default gen_random_uuid()::text,
  session_id text,
  from_agent text,
  to_agent text,
  reason_code text,                     -- explicit_request | exceptional_admission_decision | official_authority_required | unresolved_after_attempts | high_risk
  unresolved_issue text,
  context_packet jsonb default '{}',
  channel text,
  transcript_turns integer,
  created_at timestamptz default now()
);
create index if not exists transfer_events_session_idx on transfer_events(session_id);

create table if not exists conversation_summaries (
  id text primary key default gen_random_uuid()::text,
  session_id text,
  summary text,
  outcome text,
  next_steps text,
  resolved_by text,                     -- primary | specialist
  courses jsonb default '[]',
  eligibility jsonb default '[]',
  duration_seconds integer,
  created_at timestamptz default now()
);

create table if not exists tool_logs (
  id text primary key default gen_random_uuid()::text,
  session_id text,
  agent text,
  tool_name text,
  arguments jsonb,
  result jsonb,
  success boolean,
  duration_ms numeric,
  created_at timestamptz default now()
);
create index if not exists tool_logs_session_idx on tool_logs(session_id);

-- ---------- Security: server-side access only ----------
alter table courses enable row level security;
alter table eligibility_rules enable row level security;
alter table knowledge_base enable row level security;
alter table knowledge_verification enable row level security;
alter table conversations enable row level security;
alter table student_profiles enable row level security;
alter table leads enable row level security;
alter table transfer_events enable row level security;
alter table conversation_summaries enable row level security;
alter table tool_logs enable row level security;

-- Public, non-personal knowledge may be read with the anon key (optional):
drop policy if exists "public read courses" on courses;
create policy "public read courses" on courses for select using (true);
drop policy if exists "public read kb" on knowledge_base;
create policy "public read kb" on knowledge_base for select using (true);
