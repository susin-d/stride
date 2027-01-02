-- ============================================================================
-- Stride · Database indexes (PostgreSQL 16)
--
-- Run order: extensions.sql -> schema.sql -> migrations.sql -> indexes.sql
-- All statements are idempotent (IF NOT EXISTS).
-- ============================================================================

-- ---------------------------------------------------------------------------
-- Model-level indexes (server/app/models/__init__.py)
-- ---------------------------------------------------------------------------

CREATE UNIQUE INDEX IF NOT EXISTS ix_users_email ON users (email);
CREATE INDEX IF NOT EXISTS ix_users_email_normalized ON users (lower(trim(email)));

CREATE INDEX IF NOT EXISTS ix_jobs_user_id ON jobs (user_id);
CREATE INDEX IF NOT EXISTS ix_projects_user_id ON projects (user_id);
CREATE INDEX IF NOT EXISTS ix_hackathons_user_id ON hackathons (user_id);
CREATE INDEX IF NOT EXISTS ix_todos_user_id ON todos (user_id);
CREATE INDEX IF NOT EXISTS ix_milestones_user_id ON milestones (user_id);
CREATE INDEX IF NOT EXISTS ix_record_links_user_id ON record_links (user_id);
CREATE INDEX IF NOT EXISTS ix_payments_user_id ON payments (user_id);
CREATE INDEX IF NOT EXISTS ix_watchlist_items_user_id ON watchlist_items (user_id);
CREATE INDEX IF NOT EXISTS ix_documents_user_id ON documents (user_id);
CREATE INDEX IF NOT EXISTS ix_contacts_user_id ON contacts (user_id);
CREATE INDEX IF NOT EXISTS ix_notifications_user_id ON notifications (user_id);
CREATE INDEX IF NOT EXISTS ix_eve_memories_user_id ON eve_memories (user_id);
CREATE INDEX IF NOT EXISTS ix_eve_schedules_user_id ON eve_schedules (user_id);
CREATE INDEX IF NOT EXISTS ix_eve_artifacts_user_id ON eve_artifacts (user_id);
CREATE INDEX IF NOT EXISTS ix_eve_skills_user_id ON eve_skills (user_id);
CREATE INDEX IF NOT EXISTS ix_eve_sessions_user_id ON eve_sessions (user_id);
CREATE INDEX IF NOT EXISTS ix_user_settings_user_id ON user_settings (user_id);
CREATE INDEX IF NOT EXISTS ix_workspace_files_user_id ON workspace_files (user_id);
CREATE INDEX IF NOT EXISTS ix_whatsapp_chats_user_id ON whatsapp_chats (user_id);
CREATE INDEX IF NOT EXISTS ix_whatsapp_messages_user_id ON whatsapp_messages (user_id);
CREATE INDEX IF NOT EXISTS ix_whatsapp_approvals_user_id ON whatsapp_approvals (user_id);
CREATE INDEX IF NOT EXISTS ix_call_approvals_user_id ON call_approvals (user_id);

CREATE INDEX IF NOT EXISTS ix_calls_caller_id ON calls (caller_id);
CREATE INDEX IF NOT EXISTS ix_calls_receiver_id ON calls (receiver_id);

CREATE INDEX IF NOT EXISTS ix_whatsapp_messages_chat_id ON whatsapp_messages (chat_id);
CREATE INDEX IF NOT EXISTS ix_whatsapp_messages_timestamp ON whatsapp_messages (timestamp);

CREATE UNIQUE INDEX IF NOT EXISTS ix_user_settings_user_cat ON user_settings (user_id, category);
CREATE UNIQUE INDEX IF NOT EXISTS ux_integration_accounts_account ON integration_accounts (user_id, provider, account_id);
CREATE UNIQUE INDEX IF NOT EXISTS ix_workspace_files_user_path ON workspace_files (user_id, path);

-- ---------------------------------------------------------------------------
-- Performance composite indexes for pagination hot paths
-- (server/app/db/session.py -> _ensure_performance_indexes)
-- ---------------------------------------------------------------------------

CREATE INDEX IF NOT EXISTS ix_jobs_user_deleted_created ON jobs(user_id, deleted, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_projects_user_deleted_created ON projects(user_id, deleted, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_hackathons_user_deleted_created ON hackathons(user_id, deleted, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_documents_user_deleted_updated ON documents(user_id, deleted, updated_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_todos_user_deleted_due ON todos(user_id, deleted, due_date, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_todos_user_deleted_sched ON todos(user_id, deleted, scheduled_start);
CREATE INDEX IF NOT EXISTS ix_todos_user_deleted_created ON todos(user_id, deleted, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_todos_user_deleted_completed ON todos(user_id, deleted, completed, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_todos_user_milestone ON todos(user_id, milestone_id) WHERE deleted = false;
CREATE INDEX IF NOT EXISTS ix_milestones_user_deleted_created ON milestones(user_id, deleted, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_payments_user_deleted_created ON payments(user_id, deleted, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_watchlist_items_user_deleted_created ON watchlist_items(user_id, deleted, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_record_links_user_b ON record_links(user_id, b_kind, b_id);
CREATE INDEX IF NOT EXISTS ix_payments_remind_on ON payments(remind_on) WHERE deleted = false;
CREATE INDEX IF NOT EXISTS ix_timetable_blocks_user_deleted_start ON timetable_blocks(user_id, deleted, start_at, end_at);
CREATE INDEX IF NOT EXISTS ix_timetable_blocks_user_todo ON timetable_blocks(user_id, todo_id) WHERE deleted = false;
CREATE INDEX IF NOT EXISTS ix_scheduler_intake_user_status_created ON scheduler_intake_items(user_id, status, deleted, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_scheduler_intake_user_deleted_created ON scheduler_intake_items(user_id, deleted, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_scheduler_sources_user_deleted ON scheduler_sources(user_id, deleted, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_contacts_user_deleted_name ON contacts(user_id, deleted, name);
CREATE INDEX IF NOT EXISTS ix_contacts_user_deleted_created ON contacts(user_id, deleted, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_notifications_user_read_created ON notifications(user_id, read, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_notifications_user_deleted_created ON notifications(user_id, deleted, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_device_tokens_user ON device_tokens(user_id);
CREATE INDEX IF NOT EXISTS ix_calls_status_updated ON calls(status, updated_at) WHERE status='ringing';
CREATE INDEX IF NOT EXISTS ix_calls_receiver_status_updated ON calls(receiver_id, status, updated_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_calls_caller_updated ON calls(caller_id, updated_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_calls_receiver_updated ON calls(receiver_id, updated_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_whatsapp_messages_user_chat_ts ON whatsapp_messages(user_id, chat_id, timestamp DESC);
CREATE INDEX IF NOT EXISTS ix_whatsapp_messages_user_chat_del_ts ON whatsapp_messages(user_id, chat_id, deleted, timestamp DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_whatsapp_chats_user_order ON whatsapp_chats(user_id, is_pinned DESC, updated_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_whatsapp_approvals_user_created ON whatsapp_approvals(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_call_approvals_user_created ON call_approvals(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_eve_artifacts_user_updated ON eve_artifacts(user_id, updated_at DESC, id DESC) WHERE deleted=false;
CREATE INDEX IF NOT EXISTS ix_eve_sessions_user_pinned_updated ON eve_sessions(user_id, pinned, updated_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_eve_memories_user_created ON eve_memories(user_id, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_eve_schedules_user_created ON eve_schedules(user_id, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_eve_skills_user_deleted ON eve_skills(user_id, deleted);
CREATE INDEX IF NOT EXISTS ix_eve_schedules_due ON eve_schedules(next_run_at) WHERE enabled;
CREATE INDEX IF NOT EXISTS ix_calls_participants_created ON calls(caller_id, receiver_id, created_at DESC);

CREATE INDEX IF NOT EXISTS ix_user_sessions_user_created ON user_sessions(user_id, created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_user_sessions_user_last_seen ON user_sessions(user_id, last_seen_at DESC);
CREATE INDEX IF NOT EXISTS ix_user_sessions_jti ON user_sessions(token_jti);
CREATE INDEX IF NOT EXISTS ix_user_sessions_user_device ON user_sessions(user_id, device_id);

CREATE INDEX IF NOT EXISTS ix_ai_usage_user_created ON ai_usage(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_ai_usage_provider_model ON ai_usage(provider, model);

CREATE UNIQUE INDEX IF NOT EXISTS ix_studio_publications_slug ON studio_publications(slug);
CREATE INDEX IF NOT EXISTS idx_studio_publications_user_workspace ON studio_publications(user_id, workspace_id);

CREATE UNIQUE INDEX IF NOT EXISTS ix_mcp_oauth_clients_client_id ON mcp_oauth_clients(client_id);
CREATE INDEX IF NOT EXISTS ix_mcp_oauth_clients_user_created ON mcp_oauth_clients(user_id, created_at);
CREATE INDEX IF NOT EXISTS ix_mcp_oauth_codes_client_id ON mcp_oauth_codes(client_id);
CREATE INDEX IF NOT EXISTS ix_mcp_oauth_codes_user_id ON mcp_oauth_codes(user_id);
CREATE INDEX IF NOT EXISTS ix_mcp_oauth_codes_expires ON mcp_oauth_codes(expires_at);

-- ---------------------------------------------------------------------------
-- pgvector semantic recall index
-- (server/app/db/migrations/indexes.py; requires the
--  vector extension from extensions.sql. HNSW preferred, ivfflat fallback.)
-- ---------------------------------------------------------------------------

CREATE INDEX IF NOT EXISTS ix_eve_memories_embedding ON eve_memories USING hnsw (embedding vector_cosine_ops);
-- Fallback if HNSW is unavailable:
-- CREATE INDEX IF NOT EXISTS ix_eve_memories_embedding ON eve_memories USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
