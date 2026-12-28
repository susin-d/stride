"""Database mapping for watchlist items."""

from app.db.sql.table import Table
from app.models import WatchlistItem


def _item_to_dict(item: WatchlistItem) -> dict:
    return {
        "id": item.id,
        "title": item.title,
        "kind": item.kind,
        "poster_url": item.poster_url,
        "watched": item.watched,
        "episodes_watched": item.episodes_watched,
        "total_episodes": item.total_episodes,
    }


WATCHLIST_ITEMS = Table(
    WatchlistItem,
    _item_to_dict,
    writable=frozenset({"title", "kind", "poster_url", "watched", "episodes_watched", "total_episodes"}),
)
