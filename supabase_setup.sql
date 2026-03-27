-- ══════════════════════════════════════════════════════════
--  SETU — Supabase Schema
--  Paste this entire file into Supabase SQL Editor and Run
-- ══════════════════════════════════════════════════════════

-- Users table
create table if not exists setu_users (
  id          uuid        default gen_random_uuid() primary key,
  phone       text        unique not null,
  name        text        default 'Stranger',
  status      text        default 'idle',      -- idle | waiting | matched
  vibe        text,                             -- 1 | 2 | 3 | 4
  paused      boolean     default false,
  daily_limit integer     default 999,          -- 999 = unlimited (trial default)
  created_at  timestamptz default now()
);

-- Matches table
create table if not exists setu_matches (
  id           bigint      generated always as identity primary key,
  player1      text        not null,
  player2      text        not null,
  game         text        not null,            -- 20q | hottake | confess | story | trivia
  round        integer     default 0,
  active       boolean     default true,
  p1_answer    text,
  p2_answer    text,
  p1_score     integer     default 0,
  p2_score     integer     default 0,
  story        jsonb       default '[]'::jsonb,
  whose_turn   text,
  p1_connect   boolean     default false,
  p2_connect   boolean     default false,
  games_played integer     default 0,
  created_at   timestamptz default now()
);

-- Indexes for fast lookups
create index if not exists idx_setu_matches_p1  on setu_matches (player1, active);
create index if not exists idx_setu_matches_p2  on setu_matches (player2, active);
create index if not exists idx_setu_users_status on setu_users   (status);
create index if not exists idx_setu_matches_date on setu_matches  (created_at);
