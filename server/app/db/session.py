"""Async database engine, session generator, and model initialization."""

import asyncio
from collections.abc import AsyncGenerator

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.db.idle_ping import ping_idle_connections
from app.db.migrations import run_migrations


class Base(DeclarativeBase):
    pass


def get_async_db_url() -> str:
    url = settings.database_url
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+asyncpg://", 1)
    elif url.startswith("postgresql://") and not url.startswith("postgresql+asyncpg://"):
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
    return url


def _to_sync_url(url: str) -> str:
    if url.startswith("postgresql+asyncpg://"):
        url = url.replace("postgresql+asyncpg://", "postgresql+psycopg2://", 1)
    elif url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+psycopg2://", 1)
    elif url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
    elif url.startswith("sqlite+aiosqlite://"):
        url = url.replace("sqlite+aiosqlite://", "sqlite://", 1)
    return url


def get_sync_db_url() -> str:
    return _to_sync_url(settings.database_url)


async_db_url = get_async_db_url()
sync_db_url = get_sync_db_url()
is_sqlite = sync_db_url.startswith("sqlite")

# Practically every query runs on the sync engine. A request that gets no connection fails after
# pool_timeout: waiting longer would only pile up more requests behind it.
_SYNC_POOL = {
    "pool_size": settings.db_pool_size,
    "max_overflow": settings.db_max_overflow,
    "pool_recycle": 300,
    "pool_timeout": 10,
}

# Only the health check uses the async engine, so its pool is small.
engine = create_async_engine(
    async_db_url,
    echo=False,
    future=True,
    pool_pre_ping=True,
    **({} if is_sqlite else {"pool_size": 1, "max_overflow": 4, "pool_recycle": 300, "pool_timeout": 30}),
)

sync_engine = create_engine(
    sync_db_url,
    echo=False,
    future=True,
    **({} if is_sqlite else _SYNC_POOL),
)
ping_idle_connections(sync_engine)

async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that provides an asynchronous database session."""
    async with async_session_factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


def _migrate() -> None:
    if not settings.migration_database_url:
        run_migrations(sync_engine, Base.metadata)
        return
    # DATABASE_URL may use a restricted role that is not allowed to change tables
    owner_engine = create_engine(_to_sync_url(settings.migration_database_url), poolclass=NullPool)
    run_migrations(owner_engine, Base.metadata)


async def init_db() -> None:
    """Create or upgrade the database schema to match the models."""
    await asyncio.to_thread(_migrate)
