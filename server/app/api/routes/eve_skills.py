import asyncio

from fastapi import APIRouter, Response, status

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


@router.get("", response_model=EveSkillsResponse)
async def list_skills(database: DbClient, user_id: CurrentUserId):
    return {"skills": await _run(skills.list_skills, database, user_id)}


@router.post("", response_model=EveSkillResponse, status_code=status.HTTP_201_CREATED)
async def create_skill(skill: EveSkillCreate, database: DbClient, user_id: CurrentUserId):
    return await _run(skills.create_skill, database, user_id, skill.model_dump())


@router.post("/install", response_model=EveSkillResponse, status_code=status.HTTP_201_CREATED)
async def install_skill(payload: EveSkillInstallRequest, database: DbClient, user_id: CurrentUserId):
    try:
        return await run_slow(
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


@router.patch("/{skill_id}", response_model=EveSkillResponse)
async def update_skill(skill_id: str, changes: EveSkillUpdate, database: DbClient, user_id: CurrentUserId):
    return await _run(skills.update_skill, database, user_id, skill_id, changes.model_dump(exclude_none=True))


@router.delete("/{skill_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_skill(skill_id: str, database: DbClient, user_id: CurrentUserId):
    await _run(skills.delete_skill, database, user_id, skill_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
