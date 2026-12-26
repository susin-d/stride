"""User-scoped watchlist data access."""

from app.db import SqlClient
from app.db.sql.watchlist import WATCHLIST_ITEMS
from app.repositories.user_rows import UserRows


class WatchlistRepository(UserRows):
    def __init__(self, database: SqlClient, user_id: str):
        super().__init__(database, WATCHLIST_ITEMS, user_id)
