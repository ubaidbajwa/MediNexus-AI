"""Immutable tenant and facility identity data contracts.

These models validate identity structure only. They do not establish
authentication, tenant membership, facility ownership, or authorization.
Facility-to-tenant ownership must be verified against trusted application
records by future authorization logic.
"""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator


class _IdentityModel(BaseModel):
    """Common validation for immutable identity contracts."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    @field_validator("tenant_id", "facility_id", mode="after", check_fields=False)
    @classmethod
    def reject_nil_uuid(cls, value: UUID | None) -> UUID | None:
        """Reject nil UUID identifiers."""

        if value is not None and value.int == 0:
            raise ValueError("Identifier must not be a nil UUID.")
        return value

    @field_validator("display_name", mode="before", check_fields=False)
    @classmethod
    def normalize_display_name(cls, value: object) -> str:
        """Validate and normalize a display name before model construction."""

        if not isinstance(value, str):
            raise ValueError("Display name must be a string.")

        normalized = value.strip()
        if not normalized:
            raise ValueError("Display name must not be empty.")
        if len(normalized) > 200:
            raise ValueError("Display name must not exceed 200 characters.")
        if any(
            character.isspace() and character not in " \t" for character in normalized
        ):
            raise ValueError("Display name must not contain control characters.")
        if any(
            ord(character) < 32 or ord(character) == 127 for character in normalized
        ):
            raise ValueError("Display name must not contain control characters.")
        return normalized


class TenantIdentity(_IdentityModel):
    """Stable identity for a tenant organization."""

    tenant_id: UUID
    display_name: str


class FacilityIdentity(_IdentityModel):
    """Stable identity for a facility belonging to a tenant."""

    facility_id: UUID
    tenant_id: UUID
    display_name: str


class TenantScope(_IdentityModel):
    """Tenant scope, optionally narrowed to one facility.

    A missing facility identifier represents organization-wide record scope;
    it does not grant access to all facilities.
    """

    tenant_id: UUID
    facility_id: UUID | None = None
