"""Eve's chat sessions, memories and schedules."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import datetime
from typing import Any

from sqlalchemy import Text, cast, or_, select, update
from sqlalchemy.orm import Session, undefer

from app.db.sql.table import Table
from app.db.sql.values import iso
from app.models import EveMemory, EveSchedule, EveSession


def eve_session_to_dict(s: EveSession) -> dict[str, Any]:
    """Serialize EveSession model as a dictionary."""
    return {
        "id": s.id,
        "title": s.title,
        "messages": s.messages or [],
        "pinned": bool(s.pinned),
        "created_at": s.created_at.isoformat() if s.created_at else "",
        "updated_at": s.updated_at.isoformat() if s.updated_at else "",
    }


EVE_SESSIONS = Table(
    EveSession,
    eve_session_to_dict,
    writable=frozenset(
        {
            "title", "messages", "pinned",
        }
    ),
)


def find_eve_sessions(session: Session, user_id: str, text: str) -> Iterator[dict[str, Any]]:
    """Chats, newest first, whose title or stored messages contain the text.

    The messages are searched as stored, so a hit can also be in a name of a field: check the content.
    """
    stored = cast(EveSession.messages, Text)
    # JSON keeps quotes and letters like "ü" escaped
    escaped = json.dumps(text)[1:-1]
    found = or_(
        EveSession.title.icontains(text, autoescape=True),
        stored.icontains(text, autoescape=True),
        stored.icontains(escaped, autoescape=True),
    )
    statement = select(EveSession).where(EveSession.user_id == user_id, found).order_by(EveSession.updated_at.desc())
    for row in session.scalars(statement.execution_options(yield_per=20)):
        yield eve_session_to_dict(row)


def eve_memory_to_dict(m: EveMemory) -> dict[str, Any]:
    """Serialize EveMemory model as a dictionary."""
    return {
        "id": m.id,
        "content": m.content,
        "created_at": m.created_at.isoformat() if m.created_at else "",
        "updated_at": m.updated_at.isoformat() if m.updated_at else "",
    }


EVE_MEMORIES = Table(
    EveMemory,
    eve_memory_to_dict,
    writable=frozenset(
        {
            "content", "embedding",
        }
    ),
)


def eve_schedule_to_dict(s: EveSchedule) -> dict[str, Any]:
    """Serialize EveSchedule model as a dictionary."""
    return {
        "id": s.id,
        "user_id": s.user_id,
        "title": s.title or "Automated Schedule",
        "prompt": s.prompt,
        "schedule_type": s.schedule_type or "one_time",
        "action_type": s.action_type or "chat_prompt",
        "execute_at": iso(s.execute_at),
        "next_run_at": iso(s.next_run_at),
        "cron_expression": s.cron_expression,
        "enabled": bool(s.enabled),
        "last_run_at": iso(s.last_run_at),
        "created_at": s.created_at.isoformat() if s.created_at else "",
        "updated_at": s.updated_at.isoformat() if s.updated_at else "",
    }


EVE_SCHEDULES = Table(
    EveSchedule,
    eve_schedule_to_dict,
    writable=frozenset(
        {
            "title", "prompt", "schedule_type", "action_type", "cron_expression", "execute_at",
            "next_run_at", "enabled", "last_run_at",
        }
    ),
)


def list_due_schedules(session: Session, now: datetime, limit: int) -> list[dict[str, Any]]:
    """Enabled schedules of all users whose time has come, longest overdue first."""
    stmt = (
        select(EveSchedule)
        .where(EveSchedule.enabled, EveSchedule.next_run_at <= now)
        .order_by(EveSchedule.next_run_at)
        .limit(limit)
    )
    return [eve_schedule_to_dict(schedule) for schedule in session.scalars(stmt)]


def claim_due_schedule(session: Session, schedule_id: str, now: datetime, changes: dict[str, Any]) -> bool:
    """Write the changes if the schedule is still due, in one statement so that only one caller succeeds."""
    stmt = (
        update(EveSchedule)
        .where(EveSchedule.id == schedule_id, EveSchedule.enabled, EveSchedule.next_run_at <= now)
        .values(**changes, updated_at=now)
    )
    return session.execute(stmt).rowcount == 1


def _cosine_sim(a: list[float], b: list[float]) -> float:
    """In-process cosine fallback for SQLite/tests without pgvector."""
    if not a or not b or len(a) != len(b):
        return -1.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = sum(x * x for x in a) ** 0.5
    norm_b = sum(y * y for y in b) ** 0.5
    if norm_a == 0 or norm_b == 0:
        return -1.0
    return dot / (norm_a * norm_b)


def search_eve_memories(
    session: Session, user_id: str, query_embedding: list[float], limit: int = 5
) -> list[dict[str, Any]]:
    """Vector search for Eve memories (pgvector cosine) with SQLite fallback."""
    try:
        # Try pgvector: SELECT ... ORDER BY embedding <=> query_vec LIMIT
        # importing Vector ensures operator available; fallback if extension missing
        from sqlalchemy import text as _text

        # Use raw SQL for pgvector operator when available (SQLite will error and fallback)
        # HNSW index requires: embedding <=> :vec ; we normalize via cosine distance
        # Note: psycopg adapter expects vector as string " [0.1,0.2...]"
        vec_str = "[" + ",".join(str(float(x)) for x in query_embedding) + "]"
        sql = _text(
            """
            SELECT id, content, created_at, updated_at
            FROM eve_memories
            WHERE user_id = :uid AND embedding IS NOT NULL
            ORDER BY embedding <=> CAST(:vec AS vector)
            LIMIT :lim
            """
        )
        rows = session.execute(sql, {"uid": user_id, "vec": vec_str, "lim": limit}).fetchall()
        if rows:
            return [
                {
                    "id": r[0],
                    "content": r[1],
                    "created_at": r[2].isoformat() if hasattr(r[2], "isoformat") else str(r[2]),
                    "updated_at": r[3].isoformat() if hasattr(r[3], "isoformat") else str(r[3]),
                }
                for r in rows
            ]
        # Empty vector result → fallback to python scan
        raise ValueError("empty pgvector result, fallback")
    except Exception:
        # SQLite/python fallback: fetch all with embedding in one query (undefer avoids N+1 loads)
        stmt = (
            select(EveMemory)
            .where(EveMemory.user_id == user_id)
            .where(EveMemory.embedding.is_not(None))  # type: ignore
            .options(undefer(EveMemory.embedding))
        )
        candidates = session.scalars(stmt).all()
        scored = []
        for m in candidates:
            emb = getattr(m, "embedding", None)
            if isinstance(emb, str):
                # JSON-string fallback
                try:
                    import json

                    emb = json.loads(emb)
                except Exception:
                    continue
            if not emb:
                continue
            score = _cosine_sim(query_embedding, emb if isinstance(emb, list) else list(emb))
            scored.append((score, m))
        scored.sort(key=lambda x: x[0], reverse=True)
        top = [m for score, m in scored[:limit] if score > -1]
        # If no embeddings yet, fallback to recent
        if not top:
            stmt2 = select(EveMemory).where(EveMemory.user_id == user_id).order_by(EveMemory.created_at.desc()).limit(limit)
            top = session.scalars(stmt2).all()
        return [eve_memory_to_dict(m) for m in top]
