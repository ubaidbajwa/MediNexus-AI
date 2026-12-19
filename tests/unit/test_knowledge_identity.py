"""Tests for tenant and facility identity data contracts."""

from typing import Any
from uuid import UUID

import pytest
from pydantic import ValidationError

from medinexus.knowledge.identity import (
    FacilityIdentity,
    TenantIdentity,
    TenantScope,
)

IDENTITY_MODELS = (TenantIdentity, FacilityIdentity, TenantScope)
VALID_ID = UUID("11111111-1111-4111-8111-111111111111")
VALID_FACILITY_ID = UUID("22222222-2222-4222-8222-222222222222")


def test_valid_tenant_identity() -> None:
    identity = TenantIdentity(tenant_id=VALID_ID, display_name=" Synthetic Tenant ")
    assert identity.tenant_id == VALID_ID
    assert identity.display_name == "Synthetic Tenant"


def test_valid_facility_identity() -> None:
    identity = FacilityIdentity(
        facility_id=VALID_FACILITY_ID,
        tenant_id=VALID_ID,
        display_name=" Synthetic Facility ",
    )
    assert identity.facility_id == VALID_FACILITY_ID
    assert identity.tenant_id == VALID_ID
    assert identity.display_name == "Synthetic Facility"


def test_tenant_scopes() -> None:
    organization_scope = TenantScope(tenant_id=VALID_ID)
    facility_scope = TenantScope(tenant_id=VALID_ID, facility_id=VALID_FACILITY_ID)
    assert organization_scope.facility_id is None
    assert facility_scope.facility_id == VALID_FACILITY_ID


def test_uuid_strings_are_converted_and_json_round_trips() -> None:
    identity = TenantIdentity(tenant_id=str(VALID_ID), display_name="Tenant")
    restored = TenantIdentity.model_validate_json(identity.model_dump_json())
    assert restored == identity
    assert isinstance(restored.tenant_id, UUID)


@pytest.mark.parametrize("value", ["not-a-uuid", "", "1234"])
def test_malformed_uuid_is_rejected(value: str) -> None:
    with pytest.raises(ValidationError):
        TenantIdentity(tenant_id=value, display_name="Tenant")


@pytest.mark.parametrize(
    ("model", "payload"),
    [
        (TenantIdentity, {"tenant_id": UUID(int=0), "display_name": "Tenant"}),
        (
            FacilityIdentity,
            {
                "facility_id": UUID(int=0),
                "tenant_id": VALID_ID,
                "display_name": "Facility",
            },
        ),
        (
            FacilityIdentity,
            {
                "facility_id": VALID_FACILITY_ID,
                "tenant_id": UUID(int=0),
                "display_name": "Facility",
            },
        ),
        (TenantScope, {"tenant_id": UUID(int=0)}),
        (TenantScope, {"tenant_id": VALID_ID, "facility_id": UUID(int=0)}),
    ],
)
def test_nil_uuid_is_rejected_for_every_identifier_field(
    model: type[Any], payload: dict[str, Any]
) -> None:
    nil = UUID(int=0)
    assert nil in payload.values()
    with pytest.raises(ValidationError):
        model(**payload)


@pytest.mark.parametrize("model", IDENTITY_MODELS)
def test_required_fields_and_unexpected_fields_are_rejected(model: type[Any]) -> None:
    with pytest.raises(ValidationError):
        model()
    with pytest.raises(ValidationError):
        model(tenant_id=VALID_ID, unexpected="value")


@pytest.mark.parametrize("name", ["", "   ", "\t\n"])
def test_empty_or_whitespace_only_names_are_rejected(name: str) -> None:
    with pytest.raises(ValidationError):
        TenantIdentity(tenant_id=VALID_ID, display_name=name)


@pytest.mark.parametrize(
    "name", ["Tenant\nName", "Tenant\rName", "Tenant\x00Name", "Tenant\x7fName"]
)
def test_control_characters_in_names_are_rejected(name: str) -> None:
    with pytest.raises(ValidationError):
        TenantIdentity(tenant_id=VALID_ID, display_name=name)


@pytest.mark.parametrize("name", ["Tenant", "x" * 200])
def test_name_length_boundaries_are_accepted(name: str) -> None:
    assert TenantIdentity(tenant_id=VALID_ID, display_name=name).display_name == name


def test_name_over_200_characters_after_normalization_is_rejected() -> None:
    with pytest.raises(ValidationError):
        TenantIdentity(tenant_id=VALID_ID, display_name=f"  {'x' * 201}  ")


@pytest.mark.parametrize("value", [123, True, None, ["Tenant"]])
def test_non_string_names_are_rejected(value: object) -> None:
    with pytest.raises(ValidationError):
        TenantIdentity(tenant_id=VALID_ID, display_name=value)


def test_models_are_frozen() -> None:
    identity = TenantIdentity(tenant_id=VALID_ID, display_name="Tenant")
    with pytest.raises(ValidationError):
        identity.display_name = "Changed"  # type: ignore[misc]


def test_identifiers_are_not_generated() -> None:
    with pytest.raises(ValidationError):
        TenantIdentity(display_name="Tenant")  # type: ignore[call-arg]


def test_tenant_scope_accepts_explicit_none_facility() -> None:
    scope = TenantScope(tenant_id=VALID_ID, facility_id=None)
    assert scope.facility_id is None


def test_tenant_scope_without_facility_round_trips_json() -> None:
    scope = TenantScope(tenant_id=VALID_ID)
    restored = TenantScope.model_validate_json(scope.model_dump_json())
    assert restored == scope


def test_tenant_scope_rejects_null_tenant_id() -> None:
    with pytest.raises(ValidationError):
        TenantScope.model_validate({"tenant_id": None})


def test_facility_identity_rejects_null_facility_id() -> None:
    with pytest.raises(ValidationError):
        FacilityIdentity.model_validate(
            {
                "tenant_id": VALID_ID,
                "facility_id": None,
                "display_name": "Synthetic Facility",
            }
        )
