"""User account CRUD: lookup, creation (password & Google), and profile updates."""

import uuid
from datetime import datetime, timezone
from typing import Any

from app.db import SqlClient
from app.db.sql import users as users_sql
from app.models import User
from app.repositories.password import hash_password


def _merge_duplicates(session, users: list[User]) -> User:
    """Keep one of several accounts with the same email, with what it lacks from the others."""
    primary = users[0]
    for candidate in users[1:]:
        if (candidate.password_hash and not primary.password_hash) or (candidate.google_auth and not primary.google_auth):
            primary = candidate
    combined = list(primary.combined_accounts or [])
    for other in users:
        if other is primary:
            continue
        if other.password_hash and not primary.password_hash:
            primary.password_hash, primary.password_salt = other.password_hash, other.password_salt
        if other.google_auth:
            primary.google_auth = True
        primary.display_name = primary.display_name or other.display_name
        primary.avatar_url = primary.avatar_url or other.avatar_url
        primary.email_verified_at = primary.email_verified_at or other.email_verified_at
        for account in other.combined_accounts or []:
            known = any(
                a.get("email") == account.get("email") or (a.get("uid") and a.get("uid") == account.get("uid"))
                for a in combined
            )
            if not known:
                combined.append(account)
        session.delete(other)
    primary.combined_accounts = combined
    session.flush()
    return primary


def get_user_by_email(database: SqlClient, email: str) -> dict | None:
    with database.transaction() as session:
        users = users_sql.find_users_by_email(session, email)
        if not users:
            return None
        return users_sql.user_to_dict(users[0] if len(users) == 1 else _merge_duplicates(session, users))


def get_user_by_id(database: SqlClient, uid: str) -> dict | None:
    with database.transaction() as session:
        user = session.get(User, uid)
        return users_sql.user_to_dict(user) if user else None


def create_user(database: SqlClient, values: dict[str, Any], uid: str | None = None) -> dict:
    with database.transaction() as session:
        return users_sql.user_to_dict(users_sql.insert_user(session, uid or str(uuid.uuid4()), values))


def update_user(database: SqlClient, uid: str, changes: dict[str, Any]) -> dict | None:
    """Returns the changed account, or None when it does not exist."""
    with database.transaction() as session:
        user = session.get(User, uid)
        if user is None:
            return None
        users_sql.change_user(user, changes)
        return users_sql.user_to_dict(user)


def _display_name(name: str | None, email: str) -> str:
    return (name or "").strip() or email.split("@")[0]


def create_password_user(
    database: SqlClient, email: str, password_hash: str, password_salt: str, name: str | None = None
) -> dict:
    """For somebody who has proven that the address is theirs. Raises ValueError when it has an account."""
    # An account made with Google must not get a password here; its owner can add one with "Forgot password".
    if get_user_by_email(database, email):
        raise ValueError(
            "An account already exists for this email. Log in, or use Forgot password to set a password."
        )
    return create_user(
        database,
        {
            "password_hash": password_hash,
            "password_salt": password_salt,
            "email": email,
            "display_name": _display_name(name, email),
            "email_verified_at": datetime.now(timezone.utc),
        },
    )


def get_or_create_google_user(
    database: SqlClient,
    email: str,
    name: str | None = None,
    picture: str | None = None,
) -> dict:
    """The account of an address that Google has verified. A new one also has ``is_new``.

    Old accounts may have a password from a time when signing up did not check the address, so a stranger
    could have set it. It is dropped, and ``password_dropped`` tells to end the sessions made with it.
    """
    normalized_email = email.lower().strip()
    values: dict[str, Any] = {"google_auth": True}
    existing = get_user_by_email(database, normalized_email)
    if existing:
        if picture and not existing["avatar_url"]:
            values["avatar_url"] = picture
        if not existing["display_name"]:
            values["display_name"] = _display_name(name, normalized_email)
        if not existing["email_verified"]:
            values["email_verified_at"] = datetime.now(timezone.utc)
        password_dropped = bool(
            existing["password_hash"] and not existing["email_verified"] and not existing["google_auth"]
        )
        if password_dropped:
            values.update(password_hash=None, password_salt=None)
        return {**update_user(database, existing["uid"], values), "password_dropped": password_dropped}
    values.update(
        email=normalized_email,
        display_name=_display_name(name, normalized_email),
        avatar_url=picture or None,
        email_verified_at=datetime.now(timezone.utc),
    )
    return {**create_user(database, values), "is_new": True}


def mark_email_verified(database: SqlClient, uid: str) -> bool:
    return update_user(database, uid, {"email_verified_at": datetime.now(timezone.utc)}) is not None


def reset_user_password(database: SqlClient, uid: str, new_password: str) -> bool:
    """After a code or link from the inbox, which also proves that the address is theirs."""
    pwd_hash, pwd_salt = hash_password(new_password)
    changes = {"password_hash": pwd_hash, "password_salt": pwd_salt, "email_verified_at": datetime.now(timezone.utc)}
    return update_user(database, uid, changes) is not None


def update_user_profile(database: SqlClient, uid: str, display_name: str, email: str | None = None) -> dict:
    values = {"display_name": display_name.strip()}
    return update_user(database, uid, values) or create_user(database, {**values, "email": email}, uid=uid)
