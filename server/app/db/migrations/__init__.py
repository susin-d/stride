"""Automatic database migrations, run once on every server start.

1. ``schema_sync`` compares the SQLAlchemy models with the database and adds
   whatever is missing (tables, columns, indexes). Changing a model is enough.
2. ``steps`` holds one-time data changes; each is recorded in
   ``schema_migrations`` and never runs twice.

Nothing is ever dropped, renamed or retyped automatically.
"""

from app.db.migrations.runner import run_migrations

__all__ = ["run_migrations"]
