"""Typed source registry metadata contracts."""

from __future__ import annotations

from urllib.parse import urlsplit
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    ValidationError,
    field_validator,
    model_validator,
)

from medinexus.knowledge.enums import DataClassification, SourceType
from medinexus.knowledge.freshness import SourceFreshnessPolicy
from medinexus.knowledge.identity import TenantScope


class SourceRecord(BaseModel):
    """Structurally validated source metadata.

    URL validation does not establish a safe network destination, source
    authenticity, DNS validity, or acquisition authorization.

    Missing governance metadata indicates incomplete registration. A review
    owner ID identifies an assignment and requires trusted ownership verification.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: UUID
    scope: TenantScope
    source_type: SourceType
    classification: DataClassification
    display_name: str
    canonical_url: str | None = None
    review_owner_id: UUID | None = None
    freshness_policy: SourceFreshnessPolicy | None = None

    @field_validator("source_id", mode="after")
    @classmethod
    def reject_nil_source_id(cls, value: UUID) -> UUID:
        if value.int == 0:
            raise ValueError("Source identifier must not be a nil UUID.")
        return value

    @field_validator("review_owner_id", mode="after")
    @classmethod
    def reject_nil_review_owner_id(cls, value: UUID | None) -> UUID | None:
        if value is not None and value.int == 0:
            raise ValueError("Review owner identifier must not be a nil UUID.")
        return value

    @field_validator("display_name", mode="before")
    @classmethod
    def normalize_display_name(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("Display name must be a string.")
        normalized = value.strip()
        if not normalized:
            raise ValueError("Display name must not be empty.")
        if len(normalized) > 200:
            raise ValueError("Display name must not exceed 200 characters.")
        if any(
            ord(character) < 32 or ord(character) == 127 for character in normalized
        ):
            raise ValueError("Display name must not contain control characters.")
        return normalized

    @field_validator("canonical_url", mode="before")
    @classmethod
    def validate_canonical_url(cls, value: object) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("Canonical URL must be a string.")
        if value != value.strip() or any(
            character.isspace() or ord(character) < 32 or ord(character) == 127
            for character in value
        ):
            raise ValueError("Canonical URL contains invalid whitespace or controls.")
        try:
            parsed = urlsplit(value)
            hostname = parsed.hostname
            port = parsed.port
        except ValueError as error:
            raise ValueError("Canonical URL is malformed.") from error
        if parsed.scheme not in {"http", "https"} or not parsed.netloc or not hostname:
            raise ValueError("Canonical URL must be an absolute HTTP(S) URL.")
        if port is not None and not 0 <= port <= 65535:
            raise ValueError("Canonical URL contains an invalid port.")
        if parsed.username is not None or parsed.password is not None:
            raise ValueError("Canonical URL must not contain credentials.")
        if parsed.fragment:
            raise ValueError("Canonical URL must not contain a fragment.")
        return value

    @model_validator(mode="after")
    def require_website_url(self) -> SourceRecord:
        if self.source_type is SourceType.WEBSITE and self.canonical_url is None:
            raise ValueError("Website sources require a canonical URL.")
        return self


def has_complete_governance_metadata(source: SourceRecord) -> bool:
    """Check structural registration completeness independently of authorization.

    Trusted review evidence, reviewer authority, and operation-specific freshness
    and authorization checks remain separate requirements.
    """
    if type(source) is not SourceRecord:
        return False

    fields = vars(source)
    scope = fields.get("scope")
    policy = fields.get("freshness_policy")
    if (
        type(fields.get("review_owner_id")) is not UUID
        or type(scope) is not TenantScope
        or type(policy) is not SourceFreshnessPolicy
    ):
        return False

    # Validate raw field dictionaries because frozen models can bypass validation.
    try:
        SourceRecord.model_validate(
            {**fields, "scope": vars(scope), "freshness_policy": vars(policy)},
            strict=True,
        )
    except ValidationError:
        return False
    return True
