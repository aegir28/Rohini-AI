-- Rohini AI v2 schema (portable SQL: runs on Postgres 16 / Supabase and, for dev tests, on SQLite).
-- Every table carries user_id (owner) so row-level security (0002) is a one-line policy.
-- JSON is stored as TEXT; times are epoch seconds (DOUBLE PRECISION). Synthetic data only (data_class CHECK).

CREATE TABLE IF NOT EXISTS cases (
  id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL,
  language TEXT NOT NULL CHECK (language IN ('en','hi','hinglish')),
  data_class TEXT NOT NULL DEFAULT 'synthetic' CHECK (data_class = 'synthetic'),
  state TEXT NOT NULL DEFAULT 'created',
  record_version INTEGER NOT NULL DEFAULT 1,
  goal_text TEXT NOT NULL DEFAULT '',
  urgent_rule_id TEXT,
  active_run_id TEXT,
  error_code TEXT,
  created_at DOUBLE PRECISION NOT NULL,
  updated_at DOUBLE PRECISION NOT NULL
);

CREATE TABLE IF NOT EXISTS documents (
  id TEXT PRIMARY KEY,
  case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
  user_id TEXT NOT NULL,
  name TEXT NOT NULL,
  mime TEXT NOT NULL,
  sha256 TEXT NOT NULL,
  pages INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'queued',
  scan_quality TEXT,
  storage_path TEXT NOT NULL,
  created_at DOUBLE PRECISION NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_documents_case ON documents(case_id);

-- Record items: every Case Record object, versioned (nothing is overwritten).
CREATE TABLE IF NOT EXISTS record_items (
  case_id TEXT NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
  user_id TEXT NOT NULL,
  record_version INTEGER NOT NULL,
  section TEXT NOT NULL,
  item_id TEXT NOT NULL,
  item_version INTEGER NOT NULL DEFAULT 1,
  body TEXT NOT NULL,
  PRIMARY KEY (case_id, record_version, section, item_id)
);

CREATE TABLE IF NOT EXISTS runs (
  run_id TEXT PRIMARY KEY,
  case_id TEXT NOT NULL,
  user_id TEXT NOT NULL,
  state TEXT NOT NULL,
  info_json TEXT NOT NULL,
  updated_at DOUBLE PRECISION NOT NULL
);

CREATE TABLE IF NOT EXISTS checkpoints (
  case_id TEXT NOT NULL,
  user_id TEXT NOT NULL,
  step TEXT NOT NULL,
  input_hash TEXT NOT NULL,
  run_id TEXT NOT NULL,
  record_json TEXT NOT NULL,
  trace_json TEXT NOT NULL,
  status TEXT NOT NULL,
  seq INTEGER NOT NULL,
  created_at DOUBLE PRECISION NOT NULL,
  PRIMARY KEY (case_id, step, input_hash)
);
CREATE INDEX IF NOT EXISTS ix_checkpoints_run ON checkpoints(run_id, seq);

-- Background jobs (queue + recovery). The store is the source of truth; a restarted server resumes or marks incomplete.
CREATE TABLE IF NOT EXISTS jobs (
  job_id TEXT PRIMARY KEY,
  case_id TEXT NOT NULL,
  user_id TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('analyze','answers')),
  payload TEXT NOT NULL DEFAULT '{}',
  state TEXT NOT NULL CHECK (state IN ('queued','running','done','failed')),
  attempts INTEGER NOT NULL DEFAULT 0,
  error_code TEXT,
  created_at DOUBLE PRECISION NOT NULL,
  updated_at DOUBLE PRECISION NOT NULL
);

-- Traces: step, timing, model, tokens, cost, status. No patient text.
CREATE TABLE IF NOT EXISTS traces (
  id TEXT PRIMARY KEY,
  case_id TEXT NOT NULL,
  user_id TEXT NOT NULL,
  run_id TEXT NOT NULL,
  step TEXT NOT NULL,
  body TEXT NOT NULL
);

-- Share links: only a hash of the random token is stored. The result snapshot lives with the link.
CREATE TABLE IF NOT EXISTS share_links (
  token_hash TEXT PRIMARY KEY,
  case_id TEXT NOT NULL,
  user_id TEXT NOT NULL,
  result_json TEXT NOT NULL,
  created_at DOUBLE PRECISION NOT NULL,
  expires_at DOUBLE PRECISION NOT NULL,
  revoked INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS case_budget (
  case_id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL,
  spent_usd DOUBLE PRECISION NOT NULL DEFAULT 0,
  cap_usd DOUBLE PRECISION NOT NULL
);

CREATE TABLE IF NOT EXISTS user_budget (
  user_id TEXT PRIMARY KEY,
  spent_usd DOUBLE PRECISION NOT NULL DEFAULT 0,
  cap_usd DOUBLE PRECISION NOT NULL
);

CREATE TABLE IF NOT EXISTS rate_events (
  user_id TEXT NOT NULL,
  bucket TEXT NOT NULL,
  ts DOUBLE PRECISION NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_rate_user ON rate_events(user_id, bucket, ts);
