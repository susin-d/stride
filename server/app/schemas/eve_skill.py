from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, model_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Command = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=40)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
Instructions = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]


class EveSkillCreate(BaseModel):
    name: Name
    command: Command
    description: Description = ""
    instructions: Instructions


class EveSkillUpdate(BaseModel):
    name: Name | None = None
    command: Command | None = None
    description: Description | None = None
    instructions: Instructions | None = None
    enabled: bool | None = None

    @model_validator(mode="after")
    def require_change(self):
        if not self.model_fields_set:
            raise ValueError("At least one skill field is required.")
        return self


class EveSkillResponse(BaseModel):
    id: str
    name: str
    command: str
    description: str
    instructions: str
    enabled: bool
    built_in: bool


class EveSkillInstallRequest(BaseModel):
    content: str | None = Field(default=None, max_length=100_000)
    url: str | None = Field(default=None, max_length=1000, pattern=r"^https?://")
    filename: str | None = Field(default=None, max_length=160)
    command: Command | None = None

    @model_validator(mode="after")
    def require_source(self):
        if not (self.content and self.content.strip()) and not (self.url and self.url.strip()):
            raise ValueError("Provide either skill markdown content or a URL.")
        return self


class EveSkillsResponse(BaseModel):
    skills: list[EveSkillResponse] = Field(default_factory=list)
