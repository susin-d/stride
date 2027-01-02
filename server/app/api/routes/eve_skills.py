import asyncio

from fastapi import APIRouter, Response, status

from app.core.cache import CACHE_TTL_MEDIUM, cache_invalidate_prefix, cached
from app.core.dependencies import CurrentUserId, DbClient
from app.core.errors import bad_request, not_found
from app.core.threads import run_slow
from app.schemas.eve_skill import (
    EveSkillCreate,
    EveSkillInstallRequest,
    EveSkillResponse,
    EveSkillsResponse,
    EveSkillUpdate,
)
from app.services.eve import skill_installer, skills

router = APIRouter(prefix="/eve/skills")


async def _run(work, *args):
    try:
        return await asyncio.to_thread(work, *args)
    except skills.SkillNotFoundError as error:
        raise not_found(str(error)) from error
    except skills.SkillError as error:
        raise bad_request(str(error)) from error


_SKILLS_PREFIX = "eve:skills"


def _invalidate_skills(user_id: str) -> None:
    cache_invalidate_prefix(f"{_SKILLS_PREFIX}:{user_id}")


@router.get("", response_model=EveSkillsResponse)
@cached(ttl=CACHE_TTL_MEDIUM, prefix=_SKILLS_PREFIX)
async def list_skills(database: DbClient, user_id: CurrentUserId):
    return {"skills": await _run(skills.list_skills, database, user_id)}


@router.post("", response_model=EveSkillResponse, status_code=status.HTTP_201_CREATED)
async def create_skill(skill: EveSkillCreate, database: DbClient, user_id: CurrentUserId):
    created = await _run(skills.create_skill, database, user_id, skill.model_dump())
    _invalidate_skills(user_id)
    return created


@router.post("/install", response_model=EveSkillResponse, status_code=status.HTTP_201_CREATED)
async def install_skill(payload: EveSkillInstallRequest, database: DbClient, user_id: CurrentUserId):
    try:
        installed = await run_slow(
            skill_installer.install_skill,
            database,
            user_id,
            content=payload.content,
            url=payload.url,
            filename=payload.filename,
            command_override=payload.command,
        )
    except skills.SkillError as error:
        raise bad_request(str(error)) from error
    _invalidate_skills(user_id)
    return installed


@router.patch("/{skill_id}", response_model=EveSkillResponse)
async def update_skill(skill_id: str, changes: EveSkillUpdate, database: DbClient, user_id: CurrentUserId):
    updated = await _run(skills.update_skill, database, user_id, skill_id, changes.model_dump(exclude_none=True))
    _invalidate_skills(user_id)
    return updated


@router.delete("/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_skill(skill_id: str, database: DbClient, user_id: CurrentUserId):
    await _run(skills.delete_skill, database, user_id, skill_id)
    _invalidate_skills(user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
