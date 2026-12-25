-- ============================================================================
-- Stride · Database schema (PostgreSQL 16)
--
-- Mirror of the SQLAlchemy declarative models in
-- server/app/models/__init__.py (Base.metadata.create_all).
--
-- Run order: extensions.sql -> schema.sql -> migrations.sql -> indexes.sql
-- (every statement is idempotent; safe on fresh and existing databases)
--
-- Notes:
-- - Primary-key UUIDs and created_at/updated_at timestamps are Python-side
--   defaults applied by SQLAlchemy on INSERT, so no DEFAULT clauses appear.
-- - Server-side defaults for columns added later live in migrations.sql.
-- ============================================================================

CREATE TABLE IF NOT EXISTS users (
	id VARCHAR(64) NOT NULL,
	email VARCHAR(255) NOT NULL,
	name VARCHAR(255),
	display_name VARCHAR(255),
	avatar_url TEXT,
	password_hash VARCHAR(255),
	password_salt VARCHAR(255),
	google_auth JSON,
	combined_accounts JSON NOT NULL,
	pending_combine_requests JSON,
	email_verified_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS jobs (
	id VARCHAR(64) NOT NULL,
	user_id VARCHAR(64) NOT NULL,
	company VARCHAR(255) NOT NULL,
	role VARCHAR(255) NOT NULL,
	status VARCHAR(64) NOT NULL,
	location VARCHAR(255),
	work_type VARCHAR(64),
	salary VARCHAR(128),
	applied_date VARCHAR(64),
	interview_date VARCHAR(64),
	deadline VARCHAR(64),
	resume_id VARCHAR(64),
	job_url TEXT,
	notes TEXT,
	deleted BOOLEAN NOT NULL,
	deleted_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS projects (
	id VARCHAR(64) NOT NULL,
	user_id VARCHAR(64) NOT NULL,
	name VARCHAR(255) NOT NULL,
	description TEXT,
	status VARCHAR(64) NOT NULL,
	progress INTEGER NOT NULL,
	members INTEGER NOT NULL,
	technologies JSON NOT NULL,
	github_url TEXT,
	live_url TEXT,
	lifecycle_phase VARCHAR(64) NOT NULL,
	deleted BOOLEAN NOT NULL,
	deleted_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS hackathons (
	id VARCHAR(64) NOT NULL,
	user_id VARCHAR(64) NOT NULL,
	title VARCHAR(255) NOT NULL,
	organizer VARCHAR(255),
	location VARCHAR(255),
	dates VARCHAR(255),
	prize VARCHAR(128),
	status VARCHAR(64) NOT NULL,
	hackathon_url TEXT,
	source VARCHAR(128),
	notes TEXT,
	starts_at TIMESTAMP WITH TIME ZONE,
	ends_at TIMESTAMP WITH TIME ZONE,
	mode VARCHAR(64),
	team_size VARCHAR(32),
	tags JSON DEFAULT '[]',
	deleted BOOLEAN NOT NULL,
	deleted_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS milestones (
	id VARCHAR(64) NOT NULL,
	user_id VARCHAR(64) NOT NULL,
	title VARCHAR(255) NOT NULL,
	due_date VARCHAR(64),
	progress_current FLOAT NOT NULL,
	progress_target FLOAT,
	progress_unit VARCHAR(24),
	deleted BOOLEAN NOT NULL,
	deleted_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS record_links (
	id VARCHAR(64) NOT NULL,
	user_id VARCHAR(64) NOT NULL,
	a_kind VARCHAR(32) NOT NULL,
	a_id VARCHAR(64) NOT NULL,
	b_kind VARCHAR(32) NOT NULL,
	b_id VARCHAR(64) NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_record_links_pair UNIQUE (user_id, a_kind, a_id, b_kind, b_id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS payments (
	id VARCHAR(64) NOT NULL,
	user_id VARCHAR(64) NOT NULL,
	title VARCHAR(255) NOT NULL,
	kind VARCHAR(16) NOT NULL,
	amount FLOAT,
	currency VARCHAR(3) NOT NULL,
	due_date VARCHAR(10) NOT NULL,
	repeats VARCHAR(16) NOT NULL,
	billing_day INTEGER NOT NULL,
	auto_pay BOOLEAN NOT NULL,
	reminder_days INTEGER,
	remind_on VARCHAR(10),
	last_paid_on VARCHAR(10),
	completed BOOLEAN NOT NULL,
	deleted BOOLEAN NOT NULL,
	deleted_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS todos (
	id VARCHAR(64) NOT NULL,
	user_id VARCHAR(64) NOT NULL,
	title VARCHAR(255) NOT NULL,
	completed BOOLEAN NOT NULL,
	status VARCHAR(32) NOT NULL DEFAULT 'todo',
	milestone_id VARCHAR(64),
	due_date VARCHAR(64),
	priority VARCHAR(32) NOT NULL,
	duration_minutes INTEGER NOT NULL DEFAULT 30,
	scheduled_start TIMESTAMP WITH TIME ZONE,
	scheduled_end TIMESTAMP WITH TIME ZONE,
	preferred_window VARCHAR(32) NOT NULL DEFAULT 'any',
	energy_level VARCHAR(16) NOT NULL DEFAULT 'medium',
	source VARCHAR(64) NOT NULL DEFAULT 'manual',
	source_ref_id VARCHAR(255),
	auto_scheduled BOOLEAN NOT NULL DEFAULT FALSE,
	locked BOOLEAN NOT NULL DEFAULT FALSE,
	deleted BOOLEAN NOT NULL,
	deleted_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS documents (
	id VARCHAR(64) NOT NULL,
	user_id VARCHAR(64) NOT NULL,
	title VARCHAR(255) NOT NULL,
	content TEXT NOT NULL,
	folder VARCHAR(255) NOT NULL,
	tags JSON NOT NULL,
	url TEXT,
	doc_type VARCHAR(80),
	size_label VARCHAR(80),
	drive_file_id VARCHAR(255),
	deleted BOOLEAN NOT NULL,
	deleted_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS contacts (
	id VARCHAR(64) NOT NULL,
	user_id VARCHAR(64) NOT NULL,
	name VARCHAR(255) NOT NULL,
	email VARCHAR(255),
	phone VARCHAR(64),
	role VARCHAR(128),
	company VARCHAR(128),
	category VARCHAR(50) NOT NULL,
	notes TEXT,
	avatar_url TEXT,
	starred BOOLEAN NOT NULL,
	deleted BOOLEAN NOT NULL,
	deleted_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS notifications (
	id VARCHAR(64) NOT NULL,
	user_id VARCHAR(64) NOT NULL,
	title VARCHAR(255) NOT NULL,
	body TEXT NOT NULL,
	type VARCHAR(64) NOT NULL,
	read BOOLEAN NOT NULL,
	data JSON NOT NULL,
	deleted BOOLEAN NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS calls (
	id VARCHAR(64) NOT NULL,
	caller_id VARCHAR(64) NOT NULL,
	receiver_id VARCHAR(64) NOT NULL,
	status VARCHAR(64) NOT NULL,
	call_type VARCHAR(32) NOT NULL,
	duration INTEGER NOT NULL,
	messages JSON NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS eve_sessions (
	id VARCHAR(64) NOT NULL,
	user_id VARCHAR(64) NOT NULL,
	title VARCHAR(255) NOT NULL,
	messages JSON NOT NULL,
	pinned BOOLEAN NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS eve_memories (
	id VARCHAR(64) NOT NULL,
	user_id VARCHAR(64) NOT NULL,
	content TEXT NOT NULL,
	embedding VECTOR(1536),
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS eve_artifacts (
	id VARCHAR(64) NOT NULL,
	user_id VARCHAR(64) NOT NULL,
	kind VARCHAR(20) NOT NULL,
	title VARCHAR(200) NOT NULL,
	version INTEGER NOT NULL,
	content JSON NOT NULL,
	previous_versions JSON NOT NULL,
	deleted BOOLEAN NOT NULL,
	deleted_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS eve_skills (
	id VARCHAR(64) NOT NULL,
	user_id VARCHAR(64) NOT NULL,
	name VARCHAR(80) NOT NULL,
	command VARCHAR(40) NOT NULL,
	description VARCHAR(300) NOT NULL,
	instructions TEXT NOT NULL,
	enabled BOOLEAN NOT NULL,
	deleted BOOLEAN NOT NULL,
	deleted_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS eve_schedules (
	id VARCHAR(64) NOT NULL,
	user_id VARCHAR(64) NOT NULL,
	action_type VARCHAR(64) NOT NULL,
	cron_expression VARCHAR(128),
	scheduled_time TIMESTAMP WITH TIME ZONE,
	prompt TEXT,
	title VARCHAR(255),
	schedule_type VARCHAR(32),
	execute_at TIMESTAMP WITH TIME ZONE,
	next_run_at TIMESTAMP WITH TIME ZONE,
	enabled BOOLEAN NOT NULL,
	last_run_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS user_settings (
	id VARCHAR(64) NOT NULL,
	user_id VARCHAR(64) NOT NULL,
	category VARCHAR(128) NOT NULL,
	settings JSON NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS integration_accounts (
	id VARCHAR(64) NOT NULL,
	user_id VARCHAR(64) NOT NULL,
	provider VARCHAR(64) NOT NULL,
	account_id VARCHAR(64) NOT NULL,
	data JSON NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS workspace_files (
	id VARCHAR(64) NOT NULL,
	user_id VARCHAR(64) NOT NULL,
	path VARCHAR(1024) NOT NULL,
	content TEXT NOT NULL,
	is_directory BOOLEAN NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS whatsapp_chats (
	id VARCHAR(128) NOT NULL,
	user_id VARCHAR(64) NOT NULL,
	name VARCHAR(255) NOT NULL,
	phone_number VARCHAR(64),
	avatar_url TEXT,
	is_group BOOLEAN NOT NULL,
	participants JSON,
	description TEXT,
	unread_count INTEGER NOT NULL,
	last_message JSON,
	is_pinned BOOLEAN NOT NULL,
	is_muted BOOLEAN NOT NULL,
	is_archived BOOLEAN NOT NULL,
	eve_auto_reply BOOLEAN NOT NULL,
	cleared_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (user_id, id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS whatsapp_messages (
	id VARCHAR(128) NOT NULL,
	user_id VARCHAR(64) NOT NULL,
	chat_id VARCHAR(128) NOT NULL,
	sender_id VARCHAR(128) NOT NULL,
	sender_name VARCHAR(255),
	is_from_me BOOLEAN NOT NULL,
	is_eve BOOLEAN NOT NULL,
	content TEXT NOT NULL,
	timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
	status VARCHAR(64) NOT NULL,
	media JSON,
	media_data TEXT,
	reply_to_message_id VARCHAR(128),
	reactions JSON,
	is_forwarded BOOLEAN NOT NULL,
	is_starred BOOLEAN NOT NULL,
	is_pinned BOOLEAN NOT NULL,
	deleted BOOLEAN NOT NULL,
	sender_avatar_url TEXT,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	PRIMARY KEY (user_id, id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS whatsapp_approvals (
	id VARCHAR(64) NOT NULL PRIMARY KEY,
	user_id VARCHAR(64) NOT NULL REFERENCES users (id) ON DELETE CASCADE,
	chat_id VARCHAR(128) NOT NULL,
	content TEXT NOT NULL,
	as_eve BOOLEAN NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE IF NOT EXISTS call_approvals (
	id VARCHAR(64) NOT NULL PRIMARY KEY,
	user_id VARCHAR(64) NOT NULL REFERENCES users (id) ON DELETE CASCADE,
	phone_number VARCHAR(32) NOT NULL,
	message TEXT NOT NULL,
	from_eve BOOLEAN NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE IF NOT EXISTS user_sessions (
	id VARCHAR(64) NOT NULL PRIMARY KEY,
	user_id VARCHAR(64) NOT NULL REFERENCES users (id) ON DELETE CASCADE,
	device_id VARCHAR(64) NOT NULL,
	device_name VARCHAR(255) NOT NULL,
	user_agent TEXT,
	ip_address VARCHAR(64),
	token_jti VARCHAR(64) NOT NULL UNIQUE,
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
	revoked BOOLEAN NOT NULL DEFAULT FALSE,
	revoked_at TIMESTAMP WITH TIME ZONE,
	last_seen_at TIMESTAMP WITH TIME ZONE NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_usage (
	id VARCHAR(64) NOT NULL PRIMARY KEY,
	user_id VARCHAR(64) NOT NULL REFERENCES users (id) ON DELETE CASCADE,
	provider VARCHAR(64) NOT NULL,
	model VARCHAR(128) NOT NULL,
	kind VARCHAR(32) NOT NULL DEFAULT 'chat',
	prompt_tokens INTEGER NOT NULL DEFAULT 0,
	completion_tokens INTEGER NOT NULL DEFAULT 0,
	total_tokens INTEGER NOT NULL DEFAULT 0,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE IF NOT EXISTS schedulable_emails (
	id VARCHAR(64) NOT NULL PRIMARY KEY,
	user_id VARCHAR(64) NOT NULL REFERENCES users (id) ON DELETE CASCADE,
	sender VARCHAR(255) NOT NULL,
	subject VARCHAR(500) NOT NULL,
	body TEXT NOT NULL,
	received_at VARCHAR(64),
	is_schedulable BOOLEAN NOT NULL DEFAULT TRUE,
	status VARCHAR(32) NOT NULL DEFAULT 'pending',
	scheduled_target VARCHAR(32),
	scheduled_ref_id VARCHAR(64),
	deleted BOOLEAN NOT NULL DEFAULT FALSE,
	deleted_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE IF NOT EXISTS device_tokens (
	id VARCHAR(64) NOT NULL PRIMARY KEY,
	user_id VARCHAR(64) NOT NULL REFERENCES users (id) ON DELETE CASCADE,
	token TEXT NOT NULL,
	device_name VARCHAR(255) NOT NULL DEFAULT 'Unknown Device',
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE IF NOT EXISTS timetable_blocks (
	id VARCHAR(64) NOT NULL PRIMARY KEY,
	user_id VARCHAR(64) NOT NULL REFERENCES users (id) ON DELETE CASCADE,
	title VARCHAR(255) NOT NULL,
	description TEXT,
	block_type VARCHAR(32) NOT NULL DEFAULT 'event',
	start_at TIMESTAMP WITH TIME ZONE NOT NULL,
	end_at TIMESTAMP WITH TIME ZONE NOT NULL,
	all_day BOOLEAN NOT NULL DEFAULT FALSE,
	recurrence_rule VARCHAR(255),
	todo_id VARCHAR(64),
	source VARCHAR(64) NOT NULL DEFAULT 'manual',
	source_ref_id VARCHAR(255),
	external_calendar_id VARCHAR(255),
	external_event_id VARCHAR(255),
	locked BOOLEAN NOT NULL DEFAULT FALSE,
	status VARCHAR(32) NOT NULL DEFAULT 'scheduled',
	metadata JSON NOT NULL DEFAULT '{}',
	deleted BOOLEAN NOT NULL DEFAULT FALSE,
	deleted_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE IF NOT EXISTS scheduler_intake_items (
	id VARCHAR(64) NOT NULL PRIMARY KEY,
	user_id VARCHAR(64) NOT NULL REFERENCES users (id) ON DELETE CASCADE,
	source VARCHAR(64) NOT NULL,
	source_ref_id VARCHAR(255),
	source_label VARCHAR(255) NOT NULL DEFAULT '',
	raw_excerpt TEXT NOT NULL DEFAULT '',
	proposed_kind VARCHAR(32) NOT NULL DEFAULT 'todo',
	title VARCHAR(300) NOT NULL,
	notes TEXT NOT NULL DEFAULT '',
	due_date VARCHAR(64),
	start_at TIMESTAMP WITH TIME ZONE,
	end_at TIMESTAMP WITH TIME ZONE,
	duration_minutes INTEGER NOT NULL DEFAULT 30,
	priority VARCHAR(32) NOT NULL DEFAULT 'medium',
	confidence DOUBLE PRECISION NOT NULL DEFAULT 0.8,
	conflict_summary JSON NOT NULL DEFAULT '[]',
	status VARCHAR(32) NOT NULL DEFAULT 'pending',
	target_record_id VARCHAR(64),
	payload JSON NOT NULL DEFAULT '{}',
	deleted BOOLEAN NOT NULL DEFAULT FALSE,
	deleted_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE IF NOT EXISTS scheduler_sources (
	id VARCHAR(64) NOT NULL PRIMARY KEY,
	user_id VARCHAR(64) NOT NULL REFERENCES users (id) ON DELETE CASCADE,
	provider VARCHAR(64) NOT NULL,
	label VARCHAR(255) NOT NULL,
	enabled BOOLEAN NOT NULL DEFAULT TRUE,
	auto_apply BOOLEAN NOT NULL DEFAULT FALSE,
	sync_interval_minutes INTEGER NOT NULL DEFAULT 30,
	encrypted_config TEXT NOT NULL DEFAULT '',
	webhook_token_hash VARCHAR(128),
	last_synced_at TIMESTAMP WITH TIME ZONE,
	last_error TEXT,
	deleted BOOLEAN NOT NULL DEFAULT FALSE,
	deleted_at TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE IF NOT EXISTS studio_publications (
	id VARCHAR(64) NOT NULL PRIMARY KEY,
	user_id VARCHAR(64) NOT NULL REFERENCES users (id) ON DELETE CASCADE,
	workspace_id VARCHAR(128) NOT NULL,
	slug VARCHAR(64) NOT NULL UNIQUE,
	title VARCHAR(200) NOT NULL DEFAULT '',
	published_at TIMESTAMP WITH TIME ZONE NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
	CONSTRAINT uq_studio_publications_workspace UNIQUE (user_id, workspace_id)
);
