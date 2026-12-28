"""Watchlist request and response models."""

from typing import Annotated, Literal

from pydantic import AnyUrl, BaseModel, Field, StringConstraints, TypeAdapter, UrlConstraints, field_validator

_https_url = TypeAdapter(Annotated[AnyUrl, UrlConstraints(allowed_schemes=["https"], max_length=2048)])


class WatchlistEntry(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    kind: Literal["movie", "series"]
    poster_url: str | None = None
    watched: bool = False
    episodes_watched: Annotated[int, Field(ge=0, le=100000)] = 0
    total_episodes: Annotated[int | None, Field(ge=1, le=100000)] = None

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
    rating: float | None = None
    overview: str | None = None


class WatchlistRecommendation(WatchlistMatch):
    reason: str


class WatchlistCastMember(BaseModel):
    id: int | None = None
    name: str
    character: str | None = None
    profile_url: str | None = None


class WatchlistEntity(BaseModel):
    id: int
    name: str
    image_url: str | None = None


class WatchlistNextEpisode(BaseModel):
    air_date: str | None = None
    season_number: int | None = None
    episode_number: int | None = None
    name: str | None = None


class WatchlistProvider(BaseModel):
    name: str
    logo_url: str | None = None


class WatchlistWatchProviders(BaseModel):
    region: str
    link: str | None = None
    stream: list[WatchlistProvider] = []
    rent: list[WatchlistProvider] = []
    buy: list[WatchlistProvider] = []


class WatchlistSeason(BaseModel):
    season_number: int
    name: str
    episode_count: int | None = None
    air_date: str | None = None
    year: str | None = None
    overview: str | None = None
    poster_url: str | None = None
    rating: float | None = None


class WatchlistRelatedTitle(BaseModel):
    id: str
    title: str
    kind: Literal["movie", "series"]
    poster_url: str | None = None
    year: str | None = None
    rating: float | None = None


class WatchlistDetails(BaseModel):
    id: str
    title: str
    kind: Literal["movie", "series"]
    tagline: str | None = None
    overview: str | None = None
    poster_url: str | None = None
    backdrop_url: str | None = None
    release_date: str | None = None
    year: str | None = None
    certification: str | None = None
    rating: float | None = None
    vote_count: int | None = None
    genres: list[str] = []
    status: str | None = None
    original_language: str | None = None
    runtime_minutes: int | None = None
    budget: int | None = None
    revenue: int | None = None
    seasons_count: int | None = None
    episodes_count: int | None = None
    episode_runtime_minutes: int | None = None
    networks: list[str] = []
    network_links: list[WatchlistEntity] = []
    directors: list[str] = []
    director_links: list[WatchlistEntity] = []
    cast: list[WatchlistCastMember] = []
    watch_providers: WatchlistWatchProviders | None = None
    seasons: list[WatchlistSeason] = []
    next_episode_to_air: WatchlistNextEpisode | None = None
    recommendations: list[WatchlistRelatedTitle] = []
    trailer_url: str | None = None
    tmdb_url: str | None = None


class WatchlistEntityCatalog(BaseModel):
    entity_type: Literal["person", "network"]
    id: int
    name: str
    subtitle: str | None = None
    description: str | None = None
    image_url: str | None = None
    items: list[WatchlistMatch] = []
