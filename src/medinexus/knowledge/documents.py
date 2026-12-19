"""Immutable metadata contracts for knowledge documents and their versions."""

from enum import StrEnum
from typing import Annotated
from unicodedata import category
from uuid import UUID

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

from medinexus.knowledge.enums import DataClassification
from medinexus.knowledge.identity import TenantScope


def _reject_nil_uuid(value: UUID) -> UUID:
    if value.int == 0:
        raise ValueError("Identifier must not be a nil UUID.")
    return value


_DocumentIdentifier = Annotated[UUID, AfterValidator(_reject_nil_uuid)]


class DocumentFormat(StrEnum):
    """Declared format metadata, independent of file safety and authenticity."""

    HTML = "html"
    PDF = "pdf"
    TEXT = "text"
    IMAGE = "image"


class ContentFingerprint(BaseModel):
    """Declared digest and size metadata, independent of source trust or access."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    sha256: str = Field(
        strict=True, min_length=64, max_length=64, pattern=r"[0-9a-f]{64}"
    )
    size_bytes: int = Field(strict=True, ge=0)


class DocumentRecord(BaseModel):
    """Document identity, declared scope, and descriptive metadata."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    document_id: _DocumentIdentifier
    source_id: _DocumentIdentifier
    scope: TenantScope
    title: str
    document_format: DocumentFormat
    classification: DataClassification

    @field_validator("title", mode="before")
    @classmethod
    def normalize_title(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("Title must be a string.")
        if any(category(character) == "Cc" for character in value):
            raise ValueError("Title must not contain control characters.")
        title = value.strip()
        if not 1 <= len(title) <= 300:
            raise ValueError("Normalized title must contain 1 to 300 characters.")
        return title


class DocumentVersion(BaseModel):
    """Declared version metadata independent of acquisition or publication proof.

    Ownership, version uniqueness, and cross-record consistency require
    verification against trusted records.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    version_id: _DocumentIdentifier
    document_id: _DocumentIdentifier
    source_id: _DocumentIdentifier
    scope: TenantScope
    version_number: int = Field(strict=True, gt=0)
    classification: DataClassification
    content_fingerprint: ContentFingerprint
    acquired_at: AwareDatetime
    normalized_fingerprint: ContentFingerprint | None = None
