"""Changes inside the JSON of saved settings, which SQL writes differently on every database."""

from __future__ import annotations

from sqlalchemy import JSON, Connection, String, column, select, table, update

_SETTINGS = table("user_settings", column("id", String), column("category", String), column("settings", JSON))


def unset_default_timezone(conn: Connection) -> None:
    """The scheduler saved "UTC" for everybody without asking; unset, the app fills in the real time zone."""
    rows = conn.execute(select(_SETTINGS.c.id, _SETTINGS.c.settings).where(_SETTINGS.c.category == "scheduler")).all()
    for row_id, settings in rows:
        if (settings or {}).get("timezone") == "UTC":
            changed = {name: value for name, value in settings.items() if name != "timezone"}
            conn.execute(update(_SETTINGS).where(_SETTINGS.c.id == row_id).values(settings=changed))
