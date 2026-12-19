"""Shared enums for knowledge data contracts."""

from enum import StrEnum


class DataClassification(StrEnum):
    """Classification assigned to knowledge data."""

    PUBLIC = "public"
    SYNTHETIC = "synthetic"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    RESTRICTED = "restricted"


class AuthorizationStatus(StrEnum):
    """Status of source authorization."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXPIRED = "expired"
    REVOKED = "revoked"


class PermissionScope(StrEnum):
    """Scope of a source permission."""

    ACCESS = "access"
    ACQUISITION = "acquisition"
    STORAGE = "storage"
    EXTRACTION = "extraction"
    INDEXING = "indexing"
    DISPLAY = "display"
    EXTERNAL_PROCESSING = "external_processing"
    COMMERCIAL_USE = "commercial_use"


class SourceType(StrEnum):
    """Type of a knowledge source."""

    WEBSITE = "website"
    DOCUMENT = "document"
    ANNOUNCEMENT = "announcement"
    SYNTHETIC = "synthetic"
