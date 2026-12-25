from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, StringConstraints


class McpTokenCreate(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100, pattern=r"^[^<>]+$")]


class McpTokenResponse(BaseModel):
    """The token is shown once; only its session is kept."""

    token: str
    expires_at: datetime
