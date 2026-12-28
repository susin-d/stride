"""Movies and series saved by a user."""

from sqlalchemy import Boolean, Column, Index, Integer, String

from app.db.session import Base
from app.models._shared import generate_uuid
from app.models.mixins import SoftDeleteMixin, TimestampMixin, UserOwnedMixin


class WatchlistItem(UserOwnedMixin, SoftDeleteMixin, TimestampMixin, Base):
    __tablename__ = "watchlist_items"

    id = Column(String(64), primary_key=True, default=generate_uuid)
    title = Column(String(200), nullable=False)
    kind = Column(String(8), nullable=False)
    poster_url = Column(String(2048), nullable=True)
    watched = Column(Boolean, default=False, nullable=False)
    episodes_watched = Column(Integer, default=0, nullable=False)
    total_episodes = Column(Integer, nullable=True)


Index(
    "ix_watchlist_items_user_deleted_created",
    WatchlistItem.user_id,
    WatchlistItem.deleted,
    WatchlistItem.created_at.desc(),
    WatchlistItem.id.desc(),
)
