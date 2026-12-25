"""Whom Eve is talking to, and which records that person may see."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from app.services.eve.constants import PRIVATE_RESOURCES, SUPPORTED_RESOURCES

_somebody_else: ContextVar[bool] = ContextVar("eve_answers_somebody_else", default=False)


@contextmanager
def answering_somebody_else() -> Iterator[None]:
    """Tools used in here only find what people other than the user may see."""
    token = _somebody_else.set(True)
    try:
        yield
    finally:
        _somebody_else.reset(token)


def visible_resources() -> tuple[str, ...]:
    if not _somebody_else.get():
        return SUPPORTED_RESOURCES
    return tuple(resource for resource in SUPPORTED_RESOURCES if resource not in PRIVATE_RESOURCES)
