"""Documents."""

from app.db import SqlClient
from app.db.sql.documents import DOCUMENTS
from app.repositories.user_rows import UserRows
from app.schemas.document import DocumentResponse, DocumentUpsert

LIST_LIMIT = 100
_NEWEST = "modified_at"


def _rows(database: SqlClient, user_id: str) -> UserRows:
    return UserRows(database, DOCUMENTS, user_id)


def list_documents(database: SqlClient, user_id: str) -> list[DocumentResponse]:
    """The newest documents, at most LIST_LIMIT; prefer the paginated endpoint."""
    return [DocumentResponse(**row) for row in _rows(database, user_id).list(order_by=_NEWEST, limit=LIST_LIMIT)]


def list_documents_page(database: SqlClient, user_id: str, cursor: str | None, limit: int):
    rows, next_cursor, has_more = _rows(database, user_id).page(cursor, limit, order_by=_NEWEST)
    return [DocumentResponse(**row) for row in rows], next_cursor, has_more


def get_document(database: SqlClient, user_id: str, document_id: str) -> DocumentResponse | None:
    row = _rows(database, user_id).get(document_id)
    return DocumentResponse(**row) if row else None


def upsert_document(
    database: SqlClient, user_id: str, document_id: str, document: DocumentUpsert
) -> DocumentResponse:
    data = document.model_dump()
    return DocumentResponse(**{**_rows(database, user_id).save(document_id, data), **data})


def delete_document(database: SqlClient, user_id: str, document_id: str) -> bool:
    return _rows(database, user_id).soft_delete(document_id)


def restore_document(database: SqlClient, user_id: str, document_id: str) -> bool:
    return _rows(database, user_id).restore(document_id)
