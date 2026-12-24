"""What Eve remembers about a user."""

import logging

from app.db import SqlClient
from app.db.sql.eve import EVE_MEMORIES, search_eve_memories
from app.repositories.user_rows import UserRows

logger = logging.getLogger(__name__)


def list_memories(database: SqlClient, user_id: str, limit: int = 100) -> list[dict]:
    return UserRows(database, EVE_MEMORIES, user_id).list(limit=limit)


def search_memories(database: SqlClient, user_id: str, query_text: str, limit: int = 5) -> list[dict]:
    """Semantic search via pgvector; falls back to recent on no embedding."""
    try:
        from app.services.embeddings import generate_embedding, is_embedding_available

        if not is_embedding_available() or not query_text.strip():
            return list_memories(database, user_id, limit)
        query_vec = generate_embedding(query_text)
        if not query_vec:
            return list_memories(database, user_id, limit)
        with database.transaction() as session:
            return search_eve_memories(session, user_id, query_vec, limit)
    except Exception as error:  # noqa: BLE001 - the newest memories are better than none
        logger.warning("Memory search failed, using the newest ones: %s", error)
        return list_memories(database, user_id, limit)


def add_memory(database: SqlClient, user_id: str, content: str) -> dict:
    data: dict = {"content": content}
    # Try to attach pgvector embedding (best-effort, no hard fail for e2-micro without key)
    try:
        from app.services.embeddings import generate_embedding, is_embedding_available

        if is_embedding_available():
            data["embedding"] = generate_embedding(content) or None
    except Exception as error:  # noqa: BLE001 - it can still be found by date
        logger.warning("Saving a memory without its embedding: %s", error)
    return UserRows(database, EVE_MEMORIES, user_id).create(data)


def delete_memory(database: SqlClient, user_id: str, memory_id: str) -> bool:
    return UserRows(database, EVE_MEMORIES, user_id).delete(memory_id)
