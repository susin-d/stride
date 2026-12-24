from fastapi import APIRouter, Depends
from app.db import get_db_client, SqlClient

from app.core.auth import get_current_user
from app.core.cache import CACHE_TTL_LONG, cache_invalidate_prefix, cached
from app.repositories.coding_profile import load_coding_profile, save_coding_profile
from app.schemas.competitive_coding_profile import (
    CompetitiveCodingProfileResponse,
    CompetitiveCodingProfileUpdate,
)

router = APIRouter(prefix="/settings/competitive-coding")

_CC_PROFILE_PREFIX = "settings:competitive-coding"


def _invalidate_cc_profile(user_id: str) -> None:
    cache_invalidate_prefix(f"{_CC_PROFILE_PREFIX}:{user_id}")


@router.get("", response_model=CompetitiveCodingProfileResponse)
@cached(ttl=CACHE_TTL_LONG, prefix=_CC_PROFILE_PREFIX)
def get_competitive_coding_profile(
    database: SqlClient = Depends(get_db_client),
    user: dict = Depends(get_current_user),
):
    return load_coding_profile(database, user["uid"]) or CompetitiveCodingProfileResponse()


@router.put("", response_model=CompetitiveCodingProfileResponse)
def save_competitive_coding_profile(
    profile: CompetitiveCodingProfileUpdate,
    database: SqlClient = Depends(get_db_client),
    user: dict = Depends(get_current_user),
):
    saved = save_coding_profile(database, user["uid"], profile.model_dump())
    _invalidate_cc_profile(user["uid"])
    return saved
