"""Link handlers - single responsibility: how records belong together."""

from __future__ import annotations

from app.db import SqlClient
from app.schemas.record_link import RecordRef
from app.services import links
from app.services.eve.workspace_records import _clean_record_id

_CHANGED = "links"


def _record(arguments: dict, prefix: str = "") -> RecordRef:
    resource = arguments[f"{prefix}resource"]
    return RecordRef(kind=resource, id=_clean_record_id(resource, arguments[f"{prefix}record_id"]))


def handle_list_linked_records(database: SqlClient, user_id: str, arguments: dict) -> tuple[dict, None, None]:
    linked = links.list_linked_records(database, user_id, _record(arguments))
    if linked is None:
        raise ValueError("Record not found.")
    return {"linked": [record.model_dump(exclude={"link_id"}) for record in linked]}, None, None


def handle_link_records(database: SqlClient, user_id: str, arguments: dict) -> tuple[dict, str, None]:
    if links.link_records(database, user_id, _record(arguments), _record(arguments, "other_")) is None:
        raise ValueError("Record not found.")
    return {"message": "Linked."}, _CHANGED, None


def handle_unlink_records(database: SqlClient, user_id: str, arguments: dict) -> tuple[dict, str, None]:
    if not links.unlink_records(database, user_id, _record(arguments), _record(arguments, "other_")):
        raise ValueError("These records were not linked by hand.")
    return {"message": "Unlinked."}, _CHANGED, None
