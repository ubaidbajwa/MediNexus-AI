"""Tests for shared knowledge data-contract enums."""

from enum import StrEnum

import pytest

from medinexus.knowledge.enums import (
    AuthorizationStatus,
    DataClassification,
    PermissionScope,
    SourceType,
)

ENUM_CASES = (
    (
        DataClassification,
        {
            "PUBLIC": "public",
            "SYNTHETIC": "synthetic",
            "INTERNAL": "internal",
            "CONFIDENTIAL": "confidential",
            "RESTRICTED": "restricted",
        },
    ),
    (
        AuthorizationStatus,
        {
            "PENDING": "pending",
            "APPROVED": "approved",
            "REJECTED": "rejected",
            "EXPIRED": "expired",
            "REVOKED": "revoked",
        },
    ),
    (
        PermissionScope,
        {
            "ACCESS": "access",
            "ACQUISITION": "acquisition",
            "STORAGE": "storage",
            "EXTRACTION": "extraction",
            "INDEXING": "indexing",
            "DISPLAY": "display",
            "EXTERNAL_PROCESSING": "external_processing",
            "COMMERCIAL_USE": "commercial_use",
        },
    ),
    (
        SourceType,
        {
            "WEBSITE": "website",
            "DOCUMENT": "document",
            "ANNOUNCEMENT": "announcement",
            "SYNTHETIC": "synthetic",
        },
    ),
)


@pytest.mark.parametrize(("enum_type", "expected"), ENUM_CASES)
def test_enum_members_and_values(
    enum_type: type[StrEnum], expected: dict[str, str]
) -> None:
    assert {member.name: member.value for member in enum_type} == expected
    assert len(enum_type) == len(expected)


@pytest.mark.parametrize(
    ("enum_type", "value"),
    [
        (enum_type, value)
        for enum_type, expected in ENUM_CASES
        for value in expected.values()
    ],
)
def test_valid_string_conversion_and_serialization(
    enum_type: type[StrEnum], value: str
) -> None:
    member = enum_type(value)
    assert member.value == value
    assert str(member) == value


@pytest.mark.parametrize("enum_type", [case[0] for case in ENUM_CASES])
@pytest.mark.parametrize("value", ["", "PUBLIC", "unknown", " public", "public "])
def test_unknown_and_malformed_values_are_rejected(
    enum_type: type[StrEnum], value: str
) -> None:
    with pytest.raises(ValueError):
        enum_type(value)


@pytest.mark.parametrize(
    ("enum_type", "expected_count"), [(case[0], len(case[1])) for case in ENUM_CASES]
)
def test_enum_values_are_unique_without_aliases(
    enum_type: type[StrEnum], expected_count: int
) -> None:
    assert len(enum_type.__members__) == expected_count
    assert len({member.value for member in enum_type}) == expected_count
