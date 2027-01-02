-- ============================================================================
-- Stride · Idempotent migrations for pre-existing deployments
--
-- The server applies schema changes itself on start (server/app/db/migrations).
-- Use this file for manual setup, and for the row-level security policies and
-- stride_app role at the end, which are never applied automatically.
--
-- Run order: extensions.sql -> schema.sql -> migrations.sql -> indexes.sql
-- Every statement is idempotent; fresh databases may skip this file.
-- ============================================================================

-- ---------------------------------------------------------------------------
-- calls.messages
-- ---------------------------------------------------------------------------

ALTER TABLE calls ADD COLUMN IF NOT EXISTS messages JSON NOT NULL DEFAULT '[]';

-- ---------------------------------------------------------------------------
-- eve_sessions.pinned
-- ---------------------------------------------------------------------------

ALTER TABLE eve_sessions ADD COLUMN IF NOT EXISTS pinned BOOLEAN NOT NULL DEFAULT FALSE;

-- ---------------------------------------------------------------------------
-- whatsapp_messages backfills
-- ---------------------------------------------------------------------------

ALTER TABLE whatsapp_messages ADD COLUMN IF NOT EXISTS sender_avatar_url TEXT;
ALTER TABLE whatsapp_messages ADD COLUMN IF NOT EXISTS reactions JSON DEFAULT '[]';
ALTER TABLE whatsapp_messages ADD COLUMN IF NOT EXISTS is_forwarded BOOLEAN DEFAULT FALSE;
ALTER TABLE whatsapp_messages ADD COLUMN IF NOT EXISTS is_starred BOOLEAN DEFAULT FALSE;
ALTER TABLE whatsapp_messages ADD COLUMN IF NOT EXISTS is_pinned BOOLEAN DEFAULT FALSE;
ALTER TABLE whatsapp_messages ADD COLUMN IF NOT EXISTS media_data TEXT;
ALTER TABLE whatsapp_messages ADD COLUMN IF NOT EXISTS deleted BOOLEAN NOT NULL DEFAULT FALSE;

-- ---------------------------------------------------------------------------
-- whatsapp_chats backfills
-- ---------------------------------------------------------------------------

ALTER TABLE whatsapp_chats ADD COLUMN IF NOT EXISTS avatar_url TEXT;
ALTER TABLE whatsapp_chats ADD COLUMN IF NOT EXISTS participants JSON DEFAULT '[]';
ALTER TABLE whatsapp_chats ADD COLUMN IF NOT EXISTS unread_count INTEGER DEFAULT 0;
ALTER TABLE whatsapp_chats ADD COLUMN IF NOT EXISTS last_message JSON;
ALTER TABLE whatsapp_chats ADD COLUMN IF NOT EXISTS is_pinned BOOLEAN DEFAULT FALSE;
ALTER TABLE whatsapp_chats ADD COLUMN IF NOT EXISTS is_muted BOOLEAN DEFAULT FALSE;
ALTER TABLE whatsapp_chats ADD COLUMN IF NOT EXISTS is_archived BOOLEAN DEFAULT FALSE;
ALTER TABLE whatsapp_chats ADD COLUMN IF NOT EXISTS eve_auto_reply BOOLEAN DEFAULT FALSE;
ALTER TABLE whatsapp_chats ADD COLUMN IF NOT EXISTS cleared_at TIMESTAMP WITH TIME ZONE;

-- Two users can share a group, and with it the ids of its chat and messages.
DO $$ DECLARE
  target TEXT;
  current_key RECORD;
BEGIN
  FOREACH target IN ARRAY ARRAY['whatsapp_chats', 'whatsapp_messages'] LOOP
    SELECT conname, array_length(conkey, 1) AS columns INTO current_key
      FROM pg_constraint WHERE conrelid = target::regclass AND contype = 'p';
    IF current_key.columns = 1 THEN
      EXECUTE format('ALTER TABLE %I DROP CONSTRAINT %I, ADD PRIMARY KEY (user_id, id)', target, current_key.conname);
    END IF;
  END LOOP;
END $$;

-- ---------------------------------------------------------------------------
-- eve_memories embedding column (pgvector 1536-dim, text-embedding-3-small)
-- ---------------------------------------------------------------------------

ALTER TABLE eve_memories ADD COLUMN IF NOT EXISTS embedding vector(1536);

-- ---------------------------------------------------------------------------
-- documents metadata backfills (persist url/type/size/drive id from schema)
-- ---------------------------------------------------------------------------

ALTER TABLE documents ADD COLUMN IF NOT EXISTS url TEXT;
ALTER TABLE documents ADD COLUMN IF NOT EXISTS doc_type VARCHAR(80) DEFAULT 'FILE';
ALTER TABLE documents ADD COLUMN IF NOT EXISTS size_label VARCHAR(80) DEFAULT 'Unknown';
ALTER TABLE documents ADD COLUMN IF NOT EXISTS drive_file_id VARCHAR(255);

-- ---------------------------------------------------------------------------
-- hackathons structured schedule/details backfills
-- ---------------------------------------------------------------------------

ALTER TABLE hackathons ADD COLUMN IF NOT EXISTS starts_at TIMESTAMP WITH TIME ZONE;
ALTER TABLE hackathons ADD COLUMN IF NOT EXISTS ends_at TIMESTAMP WITH TIME ZONE;
ALTER TABLE hackathons ADD COLUMN IF NOT EXISTS mode VARCHAR(64);
ALTER TABLE hackathons ADD COLUMN IF NOT EXISTS team_size VARCHAR(32);
ALTER TABLE hackathons ADD COLUMN IF NOT EXISTS tags JSON DEFAULT '[]';

-- ---------------------------------------------------------------------------
-- contacts, jobs and projects fields the API accepted but did not store
-- ---------------------------------------------------------------------------

ALTER TABLE contacts ADD COLUMN IF NOT EXISTS category VARCHAR(50) NOT NULL DEFAULT 'general';
ALTER TABLE contacts ADD COLUMN IF NOT EXISTS avatar_url TEXT;
ALTER TABLE contacts ADD COLUMN IF NOT EXISTS starred BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS interview_date VARCHAR(64);
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS deadline VARCHAR(64);
ALTER TABLE projects ADD COLUMN IF NOT EXISTS github_url TEXT;
ALTER TABLE projects ADD COLUMN IF NOT EXISTS live_url TEXT;

-- ---------------------------------------------------------------------------
-- notifications display-time backfill
-- ---------------------------------------------------------------------------

ALTER TABLE notifications ADD COLUMN IF NOT EXISTS notification_time VARCHAR(32);

-- ---------------------------------------------------------------------------
-- eve_schedules scheduling backfills
-- ---------------------------------------------------------------------------

ALTER TABLE eve_schedules ADD COLUMN IF NOT EXISTS title VARCHAR(255);
ALTER TABLE eve_schedules ADD COLUMN IF NOT EXISTS schedule_type VARCHAR(32);
ALTER TABLE eve_schedules ADD COLUMN IF NOT EXISTS execute_at TIMESTAMP WITH TIME ZONE;
ALTER TABLE eve_schedules ADD COLUMN IF NOT EXISTS next_run_at TIMESTAMP WITH TIME ZONE;

-- ---------------------------------------------------------------------------
-- user_sessions (multi-device) backfills — mirrors sql/schema.sql + models
-- ---------------------------------------------------------------------------

ALTER TABLE user_sessions ADD COLUMN IF NOT EXISTS device_id VARCHAR(64);
ALTER TABLE user_sessions ADD COLUMN IF NOT EXISTS device_name VARCHAR(255);
ALTER TABLE user_sessions ADD COLUMN IF NOT EXISTS user_agent TEXT;
ALTER TABLE user_sessions ADD COLUMN IF NOT EXISTS ip_address VARCHAR(64);
ALTER TABLE user_sessions ADD COLUMN IF NOT EXISTS token_jti VARCHAR(64);
ALTER TABLE user_sessions ADD COLUMN IF NOT EXISTS expires_at TIMESTAMP WITH TIME ZONE;
ALTER TABLE user_sessions ADD COLUMN IF NOT EXISTS revoked BOOLEAN DEFAULT FALSE;
ALTER TABLE user_sessions ADD COLUMN IF NOT EXISTS revoked_at TIMESTAMP WITH TIME ZONE;
ALTER TABLE user_sessions ADD COLUMN IF NOT EXISTS last_seen_at TIMESTAMP WITH TIME ZONE;

-- ---------------------------------------------------------------------------
-- todos scheduling backfills
-- ---------------------------------------------------------------------------

ALTER TABLE todos ADD COLUMN IF NOT EXISTS duration_minutes INTEGER NOT NULL DEFAULT 30;
ALTER TABLE todos ADD COLUMN IF NOT EXISTS scheduled_start TIMESTAMP WITH TIME ZONE;
ALTER TABLE todos ADD COLUMN IF NOT EXISTS scheduled_end TIMESTAMP WITH TIME ZONE;
ALTER TABLE todos ADD COLUMN IF NOT EXISTS preferred_window VARCHAR(32) NOT NULL DEFAULT 'any';
ALTER TABLE todos ADD COLUMN IF NOT EXISTS energy_level VARCHAR(16) NOT NULL DEFAULT 'medium';
ALTER TABLE todos ADD COLUMN IF NOT EXISTS source VARCHAR(64) NOT NULL DEFAULT 'manual';
ALTER TABLE todos ADD COLUMN IF NOT EXISTS source_ref_id VARCHAR(255);
ALTER TABLE todos ADD COLUMN IF NOT EXISTS auto_scheduled BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE todos ADD COLUMN IF NOT EXISTS locked BOOLEAN NOT NULL DEFAULT FALSE;

-- ---------------------------------------------------------------------------
-- todos kanban status + milestone link
-- ---------------------------------------------------------------------------

ALTER TABLE todos ADD COLUMN IF NOT EXISTS status VARCHAR(32) NOT NULL DEFAULT 'todo';
ALTER TABLE todos ADD COLUMN IF NOT EXISTS milestone_id VARCHAR(64);
UPDATE todos SET status = 'done' WHERE completed AND status <> 'done';

-- milestones number / percentage progress
ALTER TABLE milestones ADD COLUMN IF NOT EXISTS progress_current FLOAT NOT NULL DEFAULT 0;
ALTER TABLE milestones ADD COLUMN IF NOT EXISTS progress_target FLOAT;
ALTER TABLE milestones ADD COLUMN IF NOT EXISTS progress_unit VARCHAR(24);
ALTER TABLE users ADD COLUMN IF NOT EXISTS pending_combine_requests JSON;
ALTER TABLE users ADD COLUMN IF NOT EXISTS email_verified_at TIMESTAMP WITH TIME ZONE;

-- ---------------------------------------------------------------------------
-- Row-Level Security (RLS) — defense-in-depth for multi-tenant isolation
-- Requires app to SET LOCAL app.current_user_id = '<uid>' per request.
-- See server/app/db/session.py get_session().
-- ---------------------------------------------------------------------------

-- Enable RLS on user-scoped tables (idempotent via DO block)
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'user_isolation_todos') THEN
    ALTER TABLE todos ENABLE ROW LEVEL SECURITY;
    CREATE POLICY user_isolation_todos ON todos USING (user_id = current_setting('app.current_user_id', true)) WITH CHECK (user_id = current_setting('app.current_user_id', true));
  END IF;
EXCEPTION WHEN OTHERS THEN NULL; END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'user_isolation_projects') THEN
    ALTER TABLE projects ENABLE ROW LEVEL SECURITY;
    CREATE POLICY user_isolation_projects ON projects USING (user_id = current_setting('app.current_user_id', true)) WITH CHECK (user_id = current_setting('app.current_user_id', true));
  END IF;
EXCEPTION WHEN OTHERS THEN NULL; END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'user_isolation_milestones') THEN
    ALTER TABLE milestones ENABLE ROW LEVEL SECURITY;
    CREATE POLICY user_isolation_milestones ON milestones USING (user_id = current_setting('app.current_user_id', true)) WITH CHECK (user_id = current_setting('app.current_user_id', true));
  END IF;
EXCEPTION WHEN OTHERS THEN NULL; END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'user_isolation_record_links') THEN
    ALTER TABLE record_links ENABLE ROW LEVEL SECURITY;
    CREATE POLICY user_isolation_record_links ON record_links USING (user_id = current_setting('app.current_user_id', true)) WITH CHECK (user_id = current_setting('app.current_user_id', true));
  END IF;
EXCEPTION WHEN OTHERS THEN NULL; END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'user_isolation_payments') THEN
    ALTER TABLE payments ENABLE ROW LEVEL SECURITY;
    CREATE POLICY user_isolation_payments ON payments USING (user_id = current_setting('app.current_user_id', true)) WITH CHECK (user_id = current_setting('app.current_user_id', true));
  END IF;
EXCEPTION WHEN OTHERS THEN NULL; END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'user_isolation_eve_artifacts') THEN
    ALTER TABLE eve_artifacts ENABLE ROW LEVEL SECURITY;
    CREATE POLICY user_isolation_eve_artifacts ON eve_artifacts USING (user_id = current_setting('app.current_user_id', true)) WITH CHECK (user_id = current_setting('app.current_user_id', true));
  END IF;
EXCEPTION WHEN OTHERS THEN NULL; END $$;

ALTER TABLE watchlist_items ADD COLUMN IF NOT EXISTS episodes_watched INTEGER NOT NULL DEFAULT 0;
ALTER TABLE watchlist_items ADD COLUMN IF NOT EXISTS total_episodes INTEGER;

ALTER TABLE watchlist_items ENABLE ROW LEVEL SECURITY;
DO $$ BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_policies WHERE schemaname = current_schema()
    AND tablename = 'watchlist_items' AND policyname = 'user_isolation_watchlist_items'
  ) THEN
    CREATE POLICY user_isolation_watchlist_items ON watchlist_items
      USING (user_id = current_setting('app.current_user_id', true))
      WITH CHECK (user_id = current_setting('app.current_user_id', true));
  END IF;
END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'user_isolation_eve_skills') THEN
    ALTER TABLE eve_skills ENABLE ROW LEVEL SECURITY;
    CREATE POLICY user_isolation_eve_skills ON eve_skills USING (user_id = current_setting('app.current_user_id', true)) WITH CHECK (user_id = current_setting('app.current_user_id', true));
  END IF;
EXCEPTION WHEN OTHERS THEN NULL; END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'user_isolation_documents') THEN
    ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
    CREATE POLICY user_isolation_documents ON documents USING (user_id = current_setting('app.current_user_id', true)) WITH CHECK (user_id = current_setting('app.current_user_id', true));
  END IF;
EXCEPTION WHEN OTHERS THEN NULL; END $$;

-- ---------------------------------------------------------------------------
-- Least-privilege application role (idempotent)
-- Run manually: CREATE USER stride_app WITH PASSWORD '...'; then use DATABASE_URL with stride_app
-- Grants below allow the app to work without superuser.
-- ---------------------------------------------------------------------------
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'stride_app') THEN
    CREATE ROLE stride_app LOGIN;
  END IF;
EXCEPTION WHEN OTHERS THEN NULL; END $$;
GRANT USAGE ON SCHEMA public TO stride_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO stride_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO stride_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO stride_app;
-- Todo recurring tasks, subtasks, notes, dependencies, and actual time tracking
ALTER TABLE todos ADD COLUMN IF NOT EXISTS description TEXT NOT NULL DEFAULT '';
ALTER TABLE todos ADD COLUMN IF NOT EXISTS parent_id VARCHAR(64);
ALTER TABLE todos ADD COLUMN IF NOT EXISTS recurrence_rule VARCHAR(64);
ALTER TABLE todos ADD COLUMN IF NOT EXISTS depends_on JSON NOT NULL DEFAULT '[]';
ALTER TABLE todos ADD COLUMN IF NOT EXISTS actual_minutes INTEGER NOT NULL DEFAULT 0;
