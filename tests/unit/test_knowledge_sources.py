"""Tests for source registry contracts."""

from uuid import UUID

import pytest
from pydantic import ValidationError

from medinexus.knowledge.enums import DataClassification, SourceType
from medinexus.knowledge.freshness import SourceFreshnessPolicy
from medinexus.knowledge.identity import TenantScope
from medinexus.knowledge.sources import SourceRecord, has_complete_governance_metadata

SOURCE_ID = UUID("33333333-3333-4333-8333-333333333333")
TENANT_ID = UUID("11111111-1111-4111-8111-111111111111")
REVIEW_OWNER_ID = UUID(int=4)
FRESHNESS_FIELDS = {"review_interval_seconds": 120, "max_content_age_seconds": 60}


def scope() -> TenantScope:
    return TenantScope(tenant_id=TENANT_ID)


def source_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "source_id": SOURCE_ID,
        "scope": scope(),
        "source_type": SourceType.SYNTHETIC,
        "classification": DataClassification.SYNTHETIC,
        "display_name": " Synthetic Source ",
    }
    payload.update(overrides)
    return payload


def test_valid_source_and_facility_scope() -> None:
    facility = UUID("22222222-2222-4222-8222-222222222222")
    record = SourceRecord.model_validate(
        source_payload(scope=TenantScope(tenant_id=TENANT_ID, facility_id=facility))
    )
    assert record.display_name == "Synthetic Source"
    assert record.scope.facility_id == facility


def test_website_requires_absolute_http_url() -> None:
    record = SourceRecord(
        **source_payload(
            source_type=SourceType.WEBSITE,
            canonical_url="https://example.org/hospital",
        )
    )
    assert record.canonical_url == "https://example.org/hospital"


@pytest.mark.parametrize("source_type", [SourceType.SYNTHETIC, SourceType.DOCUMENT])
def test_nonwebsite_sources_may_omit_url(source_type: SourceType) -> None:
    assert SourceRecord(**source_payload(source_type=source_type)).canonical_url is None


@pytest.mark.parametrize(
    "url",
    [
        "example.org",
        "ftp://example.org/file",
        "https://user:pass@example.org/file",
        "https://example.org/file#fragment",
        "https:///missing-host",
        "https://",
        " https://example.org ",
        "https://example.org/\npath",
    ],
)
def test_invalid_urls_are_rejected(url: str) -> None:
    with pytest.raises(ValidationError):
        SourceRecord(**source_payload(canonical_url=url))


@pytest.mark.parametrize("field", ["source_id", "scope"])
def test_required_source_fields_reject_missing_values(field: str) -> None:
    payload = source_payload()
    del payload[field]
    with pytest.raises(ValidationError):
        SourceRecord.model_validate(payload)


@pytest.mark.parametrize("value", ["not-a-uuid", UUID(int=0)])
def test_source_id_rejects_malformed_or_nil_values(value: object) -> None:
    with pytest.raises(ValidationError):
        SourceRecord.model_validate(source_payload(source_id=value))


def test_invalid_names_and_unknown_fields_are_rejected() -> None:
    with pytest.raises(ValidationError):
        SourceRecord.model_validate(source_payload(display_name="  "))
    with pytest.raises(ValidationError):
        SourceRecord.model_validate(source_payload(unexpected="value"))


def test_source_record_is_frozen_and_round_trips_json() -> None:
    record = SourceRecord(**source_payload(canonical_url="https://example.org"))
    with pytest.raises(ValidationError):
        record.display_name = "Changed"  # type: ignore[misc]
    assert SourceRecord.model_validate_json(record.model_dump_json()) == record


@pytest.mark.parametrize(
    "governance_fields",
    [
        {},
        {"review_owner_id": None, "freshness_policy": None},
        {"review_owner_id": REVIEW_OWNER_ID},
        {"freshness_policy": FRESHNESS_FIELDS},
    ],
)
def test_incomplete_governance_metadata(governance_fields: dict[str, object]) -> None:
    record = SourceRecord.model_validate(source_payload(**governance_fields))
    assert record.review_owner_id == governance_fields.get("review_owner_id")
    policy = record.freshness_policy
    policy_fields = policy.model_dump() if policy is not None else None
    assert policy_fields == governance_fields.get("freshness_policy")
    assert not has_complete_governance_metadata(record)


def test_complete_governance_metadata_round_trips_json() -> None:
    record = SourceRecord.model_validate(
        source_payload(
            review_owner_id=str(REVIEW_OWNER_ID), freshness_policy=FRESHNESS_FIELDS
        )
    )
    assert record.review_owner_id == REVIEW_OWNER_ID
    assert record.freshness_policy == SourceFreshnessPolicy.model_validate(
        FRESHNESS_FIELDS
    )
    restored = SourceRecord.model_validate_json(record.model_dump_json())
    assert restored == record
    assert has_complete_governance_metadata(restored)


@pytest.mark.parametrize("owner_id", ["not-a-uuid", UUID(int=0)])
def test_invalid_review_owner_is_rejected(owner_id: object) -> None:
    with pytest.raises(ValidationError, match="review_owner_id"):
        SourceRecord.model_validate(source_payload(review_owner_id=owner_id))


@pytest.mark.parametrize(
    "policy",
    [
        {"review_interval_seconds": True, "max_content_age_seconds": 60},
        SourceFreshnessPolicy.model_construct(
            review_interval_seconds=0, max_content_age_seconds=60
        ),
    ],
)
def test_invalid_nested_policy_is_rejected(policy: object) -> None:
    with pytest.raises(ValidationError) as error:
        SourceRecord.model_validate(source_payload(freshness_policy=policy))
    assert error.value.errors()[0]["loc"] == (
        "freshness_policy",
        "review_interval_seconds",
    )


@pytest.mark.parametrize("value", [None, {}, "source"])
def test_governance_rejects_invalid_input(value: object) -> None:
    assert not has_complete_governance_metadata(value)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "updates",
    [
        {"review_owner_id": UUID(int=0)},
        {"review_owner_id": str(REVIEW_OWNER_ID)},
        {"freshness_policy": FRESHNESS_FIELDS},
        {"scope": TenantScope.model_construct(tenant_id=UUID(int=0))},
    ],
)
def test_governance_rejects_unvalidated_updates(updates: dict[str, object]) -> None:
    record = SourceRecord.model_validate(
        source_payload(
            review_owner_id=REVIEW_OWNER_ID, freshness_policy=FRESHNESS_FIELDS
        )
    )
    assert not has_complete_governance_metadata(record.model_copy(update=updates))
    assert has_complete_governance_metadata(record)


def test_governance_rejects_constructed_source_and_nested_policy() -> None:
    policy = SourceFreshnessPolicy.model_validate(FRESHNESS_FIELDS)
    incomplete_source = SourceRecord.model_construct(  # type: ignore[call-arg]
        review_owner_id=REVIEW_OWNER_ID, freshness_policy=policy
    )
    assert not has_complete_governance_metadata(incomplete_source)

    record = SourceRecord.model_validate(
        source_payload(review_owner_id=REVIEW_OWNER_ID, freshness_policy=policy)
    )
    malformed_policy = policy.model_copy(update={"max_content_age_seconds": False})
    assert not has_complete_governance_metadata(
        record.model_copy(update={"freshness_policy": malformed_policy})
    )
