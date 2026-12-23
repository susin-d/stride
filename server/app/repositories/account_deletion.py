"""Account deletion: removal of a user document and all known subcollections.

The SQL compat layer exposes no dynamic ``.collections()`` enumerator (a
Firestore-only API), so deletion walks the fixed set of user-scoped
subcollections defined by ``db/sql/registry.py`` plus the settings paths handled
inside ``SqlClient``. WhatsApp data has its own repository.
"""

from app.db import SqlClient

from app.repositories.call_approvals import delete_call_approvals
from app.repositories.users import get_users_collection
from app.repositories.whatsapp import delete_all_whatsapp_data

# Every subcollection the app ever creates under users/{uid}.
USER_SUBCOLLECTIONS = [
    "todos",
    "milestones",
    "jobs",
    "projects",
    "hackathons",
    "documents",
    "contacts",
    "notifications",
    "eve_sessions",
    "eve_memories",
    "settings",
    "integrations",
]


def _delete_collection(collection_ref) -> None:
    for snapshot in list(collection_ref.stream()):
        collection_ref.document(snapshot.id).delete()


def delete_user_account(database: SqlClient, uid: str) -> bool:
    document_ref = get_users_collection(database).document(uid)
    if not document_ref.get().exists:
        return False
    for subcollection in USER_SUBCOLLECTIONS:
        _delete_collection(document_ref.collection(subcollection))
    delete_all_whatsapp_data(database, uid)
    delete_call_approvals(database, uid)
    document_ref.delete()
    return True
