"""Account combining: pending requests, confirmation, unlink, and info."""

from typing import Any

from sqlalchemy.orm import Session

from app.db import SqlClient
from app.db.sql.users import change_user, find_users_by_email
from app.db.sql.values import utc_now
from app.models import User


def _user(session: Session, uid: str, error: str = "User not found.") -> User:
    user = session.get(User, uid)
    if user is None:
        raise ValueError(error)
    return user


def _find_target(session: Session, uid: str | None, email: str) -> User | None:
    if uid:
        return session.get(User, uid)
    return next(iter(find_users_by_email(session, email)), None)


def _without(entries: list[dict[str, Any]] | None, *, uid: str | None = None, email: str | None = None) -> list[dict]:
    return [
        entry
        for entry in entries or []
        if not ((uid and entry.get("uid") == uid) or (email and entry.get("email") == email))
    ]


def _link(user: User, uid: str, email: str) -> None:
    """Add the other account to the user's, unless it is there already."""
    linked = user.combined_accounts or []
    if len(_without(linked, uid=uid, email=email)) == len(linked):
        change_user(user, {"combined_accounts": [*linked, {"email": email, "uid": uid, "linked_at": utc_now()}]})


def add_pending_combine_request(database: SqlClient, owner_uid: str, target_email: str) -> None:
    email = target_email.lower().strip()
    with database.transaction() as session:
        owner = _user(session, owner_uid)
        pending = owner.pending_combine_requests or []
        if len(_without(pending, email=email)) == len(pending):
            request = {"email": email, "requested_at": utc_now()}
            change_user(owner, {"pending_combine_requests": [*pending, request]})


def confirm_combine_accounts(
    database: SqlClient,
    owner_uid: str,
    target_email: str,
    target_uid: str | None = None,
) -> dict:
    """Link both accounts with each other. The target may not have an account yet."""
    email = target_email.lower().strip()
    with database.transaction() as session:
        owner = _user(session, owner_uid, "Owner account not found.")
        target = _find_target(session, target_uid, email)
        target_uid = target_uid or (target.id if target else None)
        _link(owner, target_uid or "", email)
        change_user(owner, {"pending_combine_requests": _without(owner.pending_combine_requests, email=email)})
        if target is not None and target.id != owner_uid:
            _link(target, owner_uid, owner.email)
    return {"owner_uid": owner_uid, "target_email": email, "target_uid": target_uid}


def remove_combined_account(database: SqlClient, uid: str, target_identifier: str) -> None:
    """Unlink the account with this uid or email, on both sides."""
    email = target_identifier.lower().strip()
    with database.transaction() as session:
        user = _user(session, uid)
        linked = user.combined_accounts or []
        kept = _without(linked, uid=target_identifier, email=email)
        change_user(
            user,
            {
                "combined_accounts": kept,
                "pending_combine_requests": _without(user.pending_combine_requests, email=email),
            },
        )
        for removed in (entry for entry in linked if entry not in kept):
            other = _find_target(session, removed.get("uid"), removed.get("email") or "")
            if other is not None:
                change_user(
                    other, {"combined_accounts": _without(other.combined_accounts, uid=uid, email=user.email)}
                )


def get_combined_accounts_info(database: SqlClient, uid: str) -> dict:
    with database.transaction() as session:
        user = session.get(User, uid)
        combined = (user.combined_accounts or []) if user else []
        pending = (user.pending_combine_requests or []) if user else []
    return {
        "combined_accounts": [
            {name: str(entry.get(name) or "") for name in ("uid", "email", "linked_at")} for entry in combined
        ],
        "pending_combine_requests": [
            {name: str(entry.get(name) or "") for name in ("email", "requested_at")} for entry in pending
        ],
    }
