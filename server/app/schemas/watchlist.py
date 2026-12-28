"""Watchlist request and response models."""

from typing import Annotated, Literal

from pydantic import AnyUrl, BaseModel, StringConstraints, TypeAdapter, UrlConstraints, field_validator

_https_url = TypeAdapter(Annotated[AnyUrl, UrlConstraints(allowed_schemes=["https"], max_length=2048)])


class WatchlistEntry(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    kind: Literal["movie", "series"]
    poster_url: str | None = None
    watched: bool = False

    @field_validator("poster_url")
    @classmethod
    def validate_poster_url(cls, value: str | None) -> str | None:
        if not value or not value.strip():
            return None
        url = _https_url.validate_python(value.strip())
        if url.username is not None or url.password is not None:
            raise ValueError("Poster URL cannot contain credentials.")
        normalized = str(url)
        if len(normalized) > 2048:
            raise ValueError("Poster URL is too long.")
        return normalized


class WatchlistItemResponse(WatchlistEntry):
    id: str


class WatchlistMatch(BaseModel):
    id: str
    title: str
    kind: Literal["movie", "series"]
    poster_url: str | None
    year: str | None


class WatchlistRecommendation(WatchlistMatch):
    reason: str
    rating: float | None = None
    overview: str | None = None
