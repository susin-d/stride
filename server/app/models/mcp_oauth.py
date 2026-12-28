"""SQLAlchemy models for MCP OAuth 2.1 clients and one-time authorization codes."""

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Index, String, Text

from app.db.session import Base
from app.models._shared import generate_uuid, utc_now


class McpOAuthClient(Base):
    __tablename__ = "mcp_oauth_clients"

    id = Column(String(64), primary_key=True, default=generate_uuid)
    user_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=True)
    name = Column(String(120), nullable=False)
    client_id = Column(String(96), unique=True, index=True, nullable=False)
    client_secret_hash = Column(String(128), nullable=True)
    redirect_uris = Column(Text, default="[]", nullable=False)
    is_dynamic = Column(Boolean, default=False, nullable=False)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    __table_args__ = (
        Index("ix_mcp_oauth_clients_user_created", "user_id", "created_at"),
    )


class McpOAuthCode(Base):
    __tablename__ = "mcp_oauth_codes"

    code_hash = Column(String(128), primary_key=True)
    client_id = Column(String(96), index=True, nullable=False)
    user_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    redirect_uri = Column(Text, nullable=False)
    scope = Column(String(255), default="mcp:tools", nullable=False)
    resource = Column(Text, nullable=True)
    code_challenge = Column(String(128), nullable=True)
    code_challenge_method = Column(String(16), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        Index("ix_mcp_oauth_codes_expires", "expires_at"),
    )
