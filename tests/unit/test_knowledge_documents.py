"""Regression tests for document metadata contracts using synthetic records."""

from datetime import UTC, datetime
from uuid import UUID

import pytest
from pydantic import BaseModel, ValidationError

from medinexus.knowledge.documents import (
    ContentFingerprint,
    DocumentFormat,
    DocumentRecord,
    DocumentVersion,
)
from medinexus.knowledge.enums import DataClassification

TENANT_ID = UUID(int=1)
FACILITY_ID = UUID(int=2)
DOCUMENT_ID = UUID(int=3)
SOURCE_ID = UUID(int=4)
VERSION_ID = UUID(int=5)
ACQUIRED_AT = datetime(2026, 1, 1, tzinfo=UTC)
DIGEST = "ab" * 32
FINGERPRINT: dict[str, object] = {"sha256": DIGEST, "size_bytes": 0}
DOCUMENT: dict[str, object] = {
    "document_id": str(DOCUMENT_ID),
    "source_id": SOURCE_ID,
    "scope": {"tenant_id": TENANT_ID},
    "title": "  Synthetic document  ",
    "document_format": "text",
    "classification": "synthetic",
}
VERSION: dict[str, object] = {
    "version_id": str(VERSION_ID),
    "document_id": DOCUMENT_ID,
    "source_id": SOURCE_ID,
    "scope": {"tenant_id": TENANT_ID},
    "version_number": 1,
    "classification": "synthetic",
    "content_fingerprint": FINGERPRINT,
    "acquired_at": ACQUIRED_AT,
}
MODELS: tuple[tuple[type[BaseModel], dict[str, object]], ...] = (
    (ContentFingerprint, FINGERPRINT),
    (DocumentRecord, DOCUMENT),
    (DocumentVersion, VERSION),
)


def test_document_format_values() -> None:
    assert {name: item.value for name, item in DocumentFormat.__members__.items()} == {
        "HTML": "html",
        "PDF": "pdf",
        "TEXT": "text",
        "IMAGE": "image",
    }


def test_valid_document_record() -> None:
    record = DocumentRecord.model_validate(DOCUMENT)
    assert record.document_id == DOCUMENT_ID
    assert record.source_id == SOURCE_ID
    assert record.title == "Synthetic document"
    assert record.document_format is DocumentFormat.TEXT
    assert record.classification is DataClassification.SYNTHETIC


def test_valid_version_and_fingerprints() -> None:
    normalized = {"sha256": "cd" * 32, "size_bytes": 8}
    version = DocumentVersion.model_validate(
        {**VERSION, "normalized_fingerprint": normalized}
    )
    assert version.version_id == VERSION_ID
    assert version.document_id == DOCUMENT_ID
    assert version.source_id == SOURCE_ID
    assert version.version_number == 1
    assert version.acquired_at == ACQUIRED_AT
    assert version.content_fingerprint.model_dump() == FINGERPRINT
    assert version.normalized_fingerprint is not None
    assert version.normalized_fingerprint.model_dump() == normalized
    assert DocumentVersion.model_validate_json(version.model_dump_json()) == version


@pytest.mark.parametrize(("model", "payload"), MODELS[1:])
@pytest.mark.parametrize(
    "scope_fields", [{}, {"facility_id": None}, {"facility_id": FACILITY_ID}]
)
def test_nested_scope(
    model: type[DocumentRecord] | type[DocumentVersion],
    payload: dict[str, object],
    scope_fields: dict[str, UUID | None],
) -> None:
    record = model.model_validate(
        {**payload, "scope": {"tenant_id": TENANT_ID, **scope_fields}}
    )
    assert record.scope.tenant_id == TENANT_ID
    assert record.scope.facility_id == scope_fields.get("facility_id")
    assert model.model_validate_json(record.model_dump_json()) == record


@pytest.mark.parametrize("optional_fields", [{}, {"normalized_fingerprint": None}])
def test_absent_normalized_fingerprint(optional_fields: dict[str, None]) -> None:
    version = DocumentVersion.model_validate({**VERSION, **optional_fields})
    assert version.normalized_fingerprint is None
    assert DocumentVersion.model_validate_json(version.model_dump_json()) == version


@pytest.mark.parametrize(("model", "payload"), MODELS)
def test_models_are_frozen_and_round_trip_json(
    model: type[BaseModel], payload: dict[str, object]
) -> None:
    record = model.model_validate(payload)
    field = next(iter(payload))
    with pytest.raises(ValidationError) as error:
        setattr(record, field, None)
    assert error.value.errors()[0]["type"] == "frozen_instance"
    assert model.model_validate_json(record.model_dump_json()) == record


@pytest.mark.parametrize(
    ("model", "payload", "field"),
    [(model, payload, field) for model, payload in MODELS for field in payload],
)
def test_required_fields(
    model: type[BaseModel], payload: dict[str, object], field: str
) -> None:
    missing = dict(payload)
    del missing[field]
    with pytest.raises(ValidationError) as error:
        model.model_validate(missing)
    assert error.value.errors()[0]["loc"] == (field,)


@pytest.mark.parametrize(("model", "payload"), MODELS)
def test_unexpected_fields(model: type[BaseModel], payload: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        model.model_validate({**payload, "unexpected": True})


@pytest.mark.parametrize(
    ("model", "payload", "field"),
    [
        (model, payload, field)
        for model, payload in MODELS[1:]
        for field in payload
        if field.endswith("_id")
    ],
)
@pytest.mark.parametrize("value", ["invalid-uuid", UUID(int=0)])
def test_invalid_identifiers(
    model: type[BaseModel], payload: dict[str, object], field: str, value: object
) -> None:
    with pytest.raises(ValidationError):
        model.model_validate({**payload, field: value})


@pytest.mark.parametrize(
    "title", ["", "   ", 42, b"Title", "a\x00b", "a\x85b", "Title\n", "x" * 301]
)
def test_invalid_titles(title: object) -> None:
    with pytest.raises(ValidationError):
        DocumentRecord.model_validate({**DOCUMENT, "title": title})


@pytest.mark.parametrize("length", [1, 300])
def test_title_length_after_normalization(length: int) -> None:
    title = "x" * length
    record = DocumentRecord.model_validate({**DOCUMENT, "title": f" {title} "})
    assert record.title == title


@pytest.mark.parametrize(
    ("model", "payload", "field"),
    [
        (DocumentRecord, DOCUMENT, "document_format"),
        (DocumentRecord, DOCUMENT, "classification"),
        (DocumentVersion, VERSION, "classification"),
    ],
)
def test_unknown_enums(
    model: type[BaseModel], payload: dict[str, object], field: str
) -> None:
    with pytest.raises(ValidationError):
        model.model_validate({**payload, field: "unknown"})


@pytest.mark.parametrize(
    "digest",
    [
        DIGEST[:-1],
        DIGEST + "0",
        DIGEST.upper(),
        "g" + DIGEST[1:],
        DIGEST + "\n",
        1,
        DIGEST.encode(),
    ],
)
def test_invalid_digest(digest: object) -> None:
    with pytest.raises(ValidationError):
        ContentFingerprint.model_validate({**FINGERPRINT, "sha256": digest})


@pytest.mark.parametrize("value", [True, "1", 1.0, -1])
def test_strict_content_size(value: object) -> None:
    with pytest.raises(ValidationError):
        ContentFingerprint.model_validate({**FINGERPRINT, "size_bytes": value})


@pytest.mark.parametrize("value", [True, "1", 1.0, 0, -1])
def test_strict_version_number(value: object) -> None:
    with pytest.raises(ValidationError):
        DocumentVersion.model_validate({**VERSION, "version_number": value})


def test_naive_acquisition_timestamp() -> None:
    with pytest.raises(ValidationError):
        DocumentVersion.model_validate({**VERSION, "acquired_at": datetime(2026, 1, 1)})


@pytest.mark.parametrize("field", ["content_fingerprint", "normalized_fingerprint"])
def test_invalid_nested_fingerprint(field: str) -> None:
    with pytest.raises(ValidationError) as error:
        DocumentVersion.model_validate({**VERSION, field: {"sha256": DIGEST}})
    assert error.value.errors()[0]["loc"] == (field, "size_bytes")


def test_invalid_nested_scope() -> None:
    with pytest.raises(ValidationError) as error:
        DocumentVersion.model_validate({**VERSION, "scope": {"facility_id": None}})
    assert error.value.errors()[0]["loc"] == ("scope", "tenant_id")
