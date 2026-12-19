"""Tests for source authorization contracts."""

from datetime import UTC, datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from medinexus.knowledge.enums import AuthorizationStatus, PermissionScope
from medinexus.knowledge.identity import TenantScope
from medinexus.knowledge.permissions import SourceAuthorization

AUTH_ID = UUID("44444444-4444-4444-8444-444444444444")
SOURCE_ID = UUID("33333333-3333-4333-8333-333333333333")
TENANT_ID = UUID("11111111-1111-4111-8111-111111111111")
GRANTED = datetime(2026, 1, 1, tzinfo=UTC)
EXPIRED = datetime(2026, 2, 1, tzinfo=UTC)


def authorization_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "authorization_id": AUTH_ID,
        "source_id": SOURCE_ID,
        "scope": TenantScope(tenant_id=TENANT_ID),
    }
    payload.update(overrides)
    return payload


def approved_payload(**overrides: object) -> dict[str, object]:
    payload = authorization_payload(
        status=AuthorizationStatus.APPROVED,
        permissions=frozenset({PermissionScope.ACQUISITION}),
        authority_reference="authority-001",
        evidence_reference="evidence-001",
        granted_at=GRANTED,
    )
    payload.update(overrides)
    return payload


def test_default_pending_authorization() -> None:
    record = SourceAuthorization(**authorization_payload())
    assert record.status is AuthorizationStatus.PENDING
    assert record.permissions == frozenset()


def test_valid_approved_authorization_and_round_trip() -> None:
    record = SourceAuthorization(**approved_payload(expires_at=EXPIRED))
    restored = SourceAuthorization.model_validate_json(record.model_dump_json())
    assert restored == record
    assert isinstance(restored.permissions, frozenset)


@pytest.mark.parametrize("reviewed_at", [None, datetime(2026, 1, 2, tzinfo=UTC)])
def test_review_timestamp_is_separate_from_authorization_expiry(
    reviewed_at: datetime | None,
) -> None:
    record = SourceAuthorization.model_validate(
        approved_payload(reviewed_at=reviewed_at)
    )
    assert record.reviewed_at == reviewed_at
    assert record.granted_at == GRANTED
    assert record.expires_at is None
    assert record.status is AuthorizationStatus.APPROVED


@pytest.mark.parametrize(
    "field",
    ["authority_reference", "evidence_reference", "granted_at", "permissions"],
)
def test_approved_authorization_requires_metadata(field: str) -> None:
    payload = approved_payload()
    payload[field] = None if field != "permissions" else frozenset()
    with pytest.raises(ValidationError):
        SourceAuthorization.model_validate(payload)


def test_unknown_status_and_permission_values_are_rejected() -> None:
    with pytest.raises(ValidationError):
        SourceAuthorization.model_validate(authorization_payload(status="unknown"))
    with pytest.raises(ValidationError):
        SourceAuthorization.model_validate(approved_payload(permissions={"unknown"}))


def test_naive_and_invalid_chronological_timestamps_are_rejected() -> None:
    with pytest.raises(ValidationError):
        SourceAuthorization.model_validate(
            approved_payload(granted_at=datetime(2026, 1, 1))
        )
    with pytest.raises(ValidationError):
        SourceAuthorization.model_validate(approved_payload(expires_at=GRANTED))
    with pytest.raises(ValidationError):
        SourceAuthorization.model_validate(
            authorization_payload(granted_at=EXPIRED, revoked_at=GRANTED)
        )


def test_revocation_consistency() -> None:
    record = SourceAuthorization(
        **authorization_payload(status=AuthorizationStatus.REVOKED, revoked_at=GRANTED)
    )
    assert record.revoked_at == GRANTED
    with pytest.raises(ValidationError):
        SourceAuthorization(**approved_payload(revoked_at=EXPIRED))
    with pytest.raises(ValidationError):
        SourceAuthorization(**authorization_payload(status=AuthorizationStatus.REVOKED))


@pytest.mark.parametrize("value", ["", "   ", "reference\nvalue", "x" * 501])
def test_invalid_references_are_rejected(value: str) -> None:
    with pytest.raises(ValidationError):
        SourceAuthorization.model_validate(
            authorization_payload(authority_reference=value)
        )


def test_identifiers_and_unknown_fields_are_rejected() -> None:
    with pytest.raises(ValidationError):
        SourceAuthorization.model_validate(
            authorization_payload(authorization_id=UUID(int=0))
        )
    with pytest.raises(ValidationError):
        SourceAuthorization.model_validate(authorization_payload(unexpected="value"))


def test_authorization_is_frozen_and_permissions_are_immutable() -> None:
    record = SourceAuthorization(**approved_payload())
    with pytest.raises(ValidationError):
        record.status = AuthorizationStatus.REVOKED  # type: ignore[misc]
    with pytest.raises(AttributeError):
        record.permissions.add(PermissionScope.ACCESS)  # type: ignore[attr-defined]
