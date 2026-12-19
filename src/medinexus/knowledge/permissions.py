"""Typed source authorization metadata contracts."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from medinexus.knowledge.enums import AuthorizationStatus, PermissionScope
from medinexus.knowledge.identity import TenantScope


class SourceAuthorization(BaseModel):
    """Structurally valid authorization metadata, not active enforcement."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    authorization_id: UUID
    source_id: UUID
    scope: TenantScope
    status: AuthorizationStatus = AuthorizationStatus.PENDING
    permissions: frozenset[PermissionScope] = Field(default_factory=frozenset)
    authority_reference: str | None = None
    evidence_reference: str | None = None
    granted_at: datetime | None = None
    expires_at: datetime | None = None
    revoked_at: datetime | None = None
    reviewed_at: datetime | None = None

    @field_validator("authorization_id", "source_id", mode="after")
    @classmethod
    def reject_nil_ids(cls, value: UUID) -> UUID:
        if value.int == 0:
            raise ValueError("Identifier must not be a nil UUID.")
        return value

    @field_validator("authority_reference", "evidence_reference", mode="before")
    @classmethod
    def validate_reference(cls, value: object) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("Reference must be a string.")
        normalized = value.strip()
        if not normalized:
            raise ValueError("Reference must not be empty.")
        if len(normalized) > 500:
            raise ValueError("Reference must not exceed 500 characters.")
        if any(
            ord(character) < 32 or ord(character) == 127 for character in normalized
        ):
            raise ValueError("Reference must not contain control characters.")
        return normalized

    @field_validator("granted_at", "expires_at", "revoked_at", "reviewed_at")
    @classmethod
    def require_aware_timestamp(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("Timestamps must be timezone-aware.")
        return value

    @model_validator(mode="after")
    def validate_authorization_record(self) -> SourceAuthorization:
        if self.expires_at is not None and self.granted_at is not None:
            if self.expires_at <= self.granted_at:
                raise ValueError("Expiration must be later than grant time.")
        if self.revoked_at is not None and self.granted_at is not None:
            if self.revoked_at < self.granted_at:
                raise ValueError("Revocation cannot precede grant time.")
        if self.status is AuthorizationStatus.APPROVED:
            if not self.permissions:
                raise ValueError("Approved authorization requires permissions.")
            if not self.authority_reference or not self.evidence_reference:
                raise ValueError("Approved authorization requires references.")
            if self.granted_at is None:
                raise ValueError("Approved authorization requires grant time.")
            if self.revoked_at is not None:
                raise ValueError("Approved authorization cannot be revoked.")
        if self.status is AuthorizationStatus.REVOKED and self.revoked_at is None:
            raise ValueError("Revoked authorization requires revocation time.")
        return self
