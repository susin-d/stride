"""Hackathons the user added, and which public hackathon sites they follow."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.db import SqlClient
from app.db.sql.hackathons import HACKATHONS
from app.repositories.settings import load_setting, save_setting
from app.repositories.user_rows import UserRows
from app.schemas.workspace import HackathonCreate, HackathonUpdate

_SOURCES_SETTING = "hackathon_sources"


class HackathonRepository:
    def __init__(self, database: SqlClient, user_id: str):
        self._rows = UserRows(database, HACKATHONS, user_id)
        self.get = self._rows.get
        self.delete = self._rows.soft_delete
        self.restore = self._rows.restore
        self.restore_and_get = self._rows.restore_and_get

    def list(self, limit: int | None = None) -> list[dict[str, Any]]:
        """In the order they start."""
        return self._rows.list(order_by="starts_at", descending=False, limit=limit)

    def list_upcoming(self) -> list[dict[str, Any]]:
        """Those that have not ended yet, marked as added by the user."""
        now = datetime.now(timezone.utc)
        return [
            {**hackathon, "source": "manual"}
            for hackathon in self.list()
            if hackathon["ends_at"] and _as_utc(hackathon["ends_at"]) >= now
        ]

    def create(self, hackathon: HackathonCreate) -> dict[str, Any]:
        return self._rows.create(hackathon.model_dump())

    def update(self, hackathon_id: str, changes: HackathonUpdate) -> dict[str, Any] | None:
        return self._rows.update(hackathon_id, changes.model_dump(exclude_unset=True))


def _as_utc(text: str) -> datetime:
    moment = datetime.fromisoformat(text)
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def enabled_sources(database: SqlClient, user_id: str) -> list[str]:
    return (load_setting(database, user_id, _SOURCES_SETTING) or {}).get("enabled", [])


def save_enabled_sources(database: SqlClient, user_id: str, enabled: list[str]) -> None:
    save_setting(database, user_id, _SOURCES_SETTING, {"enabled": enabled})
