"""Regression tests for source authorization using synthetic records."""

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta, timezone, tzinfo
from uuid import UUID

import pytest

from medinexus.knowledge.authorization import (
    AuthorizationDecision,
    AuthorizationDecisionReason,
    evaluate_source_authorization,
)
from medinexus.knowledge.enums import (
    AuthorizationStatus,
    DataClassification,
    PermissionScope,
    SourceType,
)
from medinexus.knowledge.freshness import SourceFreshnessPolicy
from medinexus.knowledge.identity import TenantScope
from medinexus.knowledge.permissions import SourceAuthorization
from medinexus.knowledge.sources import SourceRecord

Reason = AuthorizationDecisionReason

NOW = datetime(2026, 1, 1, 12, tzinfo=UTC)
SECOND = timedelta(seconds=1)
TICK = timedelta(microseconds=1)
OFFSET = timezone(timedelta(hours=5))
ORG = TenantScope(tenant_id=UUID(int=1))
FACILITY = TenantScope(tenant_id=UUID(int=1), facility_id=UUID(int=2))
SOURCE = SourceRecord(
    source_id=UUID(int=3),
    scope=ORG,
    source_type=SourceType.SYNTHETIC,
    classification=DataClassification.SYNTHETIC,
    display_name="Synthetic fixture",
    review_owner_id=UUID(int=4),
    freshness_policy=SourceFreshnessPolicy(
        review_interval_seconds=60, max_content_age_seconds=1
    ),
)
APPROVED = SourceAuthorization(
    authorization_id=UUID(int=5),
    source_id=SOURCE.source_id,
    scope=ORG,
    status=AuthorizationStatus.APPROVED,
    permissions=frozenset({PermissionScope.ACCESS}),
    authority_reference="synthetic-authority",
    evidence_reference="synthetic-evidence",
    granted_at=NOW,
    reviewed_at=NOW - SECOND,
)


def evaluate(
    source: SourceRecord = SOURCE,
    authorization: SourceAuthorization | None = APPROVED,
    scope: TenantScope = ORG,
    permission: PermissionScope = PermissionScope.ACCESS,
    at: datetime = NOW,
) -> AuthorizationDecision:
    return evaluate_source_authorization(source, authorization, scope, permission, at)


@pytest.mark.parametrize("permission", list(PermissionScope))
@pytest.mark.parametrize(
    "classification", [DataClassification.PUBLIC, DataClassification.SYNTHETIC]
)
def test_exact_permission_at_grant_boundary(
    permission: PermissionScope, classification: DataClassification
) -> None:
    source = SOURCE.model_copy(update={"classification": classification})
    authorization = APPROVED.model_copy(update={"permissions": frozenset({permission})})
    decision = evaluate(source, authorization, permission=permission)
    assert decision == AuthorizationDecision(Reason.ALLOWED)
    assert decision.allowed
    assert decision == evaluate(
        source, authorization, permission=permission, at=NOW.astimezone(OFFSET)
    )


def test_missing_authorization() -> None:
    assert evaluate(authorization=None).reason is Reason.MISSING_AUTHORIZATION


@pytest.mark.parametrize(
    ("source_scope", "caller_scope"),
    [
        (ORG, TenantScope(tenant_id=UUID(int=9))),
        (FACILITY, TenantScope(tenant_id=UUID(int=1), facility_id=UUID(int=9))),
        (ORG, FACILITY),
        (FACILITY, ORG),
    ],
)
def test_scope_matching_for_caller_and_grant(
    source_scope: TenantScope, caller_scope: TenantScope
) -> None:
    source = SOURCE.model_copy(update={"scope": source_scope})
    grant = APPROVED.model_copy(update={"scope": source_scope})
    assert evaluate(source, grant, caller_scope).reason is Reason.SCOPE_MISMATCH
    grant = grant.model_copy(update={"scope": caller_scope})
    assert evaluate(source, grant, source_scope).reason is Reason.SCOPE_MISMATCH


def test_source_mismatch_precedes_scope_and_classification() -> None:
    source = SOURCE.model_copy(update={"classification": DataClassification.RESTRICTED})
    grant = APPROVED.model_copy(update={"source_id": UUID(int=9)})
    assert evaluate(source, grant, FACILITY).reason is Reason.SOURCE_MISMATCH
    assert evaluate(source, APPROVED, FACILITY).reason is Reason.SCOPE_MISMATCH


@pytest.mark.parametrize(
    "classification",
    [
        DataClassification.INTERNAL,
        DataClassification.CONFIDENTIAL,
        DataClassification.RESTRICTED,
    ],
)
def test_prohibited_classifications(classification: DataClassification) -> None:
    source = SOURCE.model_copy(update={"classification": classification})
    assert evaluate(source).reason is Reason.CLASSIFICATION_DENIED


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("review_owner_id", None),
        ("review_owner_id", UUID(int=0)),
        ("freshness_policy", None),
        (
            "freshness_policy",
            SourceFreshnessPolicy.model_construct(
                review_interval_seconds=0, max_content_age_seconds=1
            ),
        ),
    ],
)
def test_governance_is_required(field: str, value: object) -> None:
    source = SOURCE.model_copy(update={field: value})
    assert evaluate(source).reason is Reason.GOVERNANCE_INCOMPLETE


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (AuthorizationStatus.APPROVED, Reason.ALLOWED),
        (AuthorizationStatus.PENDING, Reason.STATUS_DENIED),
        (AuthorizationStatus.REJECTED, Reason.STATUS_DENIED),
        (AuthorizationStatus.EXPIRED, Reason.STATUS_DENIED),
        (AuthorizationStatus.REVOKED, Reason.AUTHORIZATION_REVOKED),
        ("approved", Reason.STATUS_DENIED),
        ("unknown", Reason.STATUS_DENIED),
    ],
)
def test_status_gate(status: object, expected: Reason) -> None:
    updates = {
        "status": status,
        "revoked_at": NOW if status is AuthorizationStatus.REVOKED else None,
    }
    grant = APPROVED.model_copy(update=updates)
    assert evaluate(authorization=grant).reason is expected


@pytest.mark.parametrize(
    ("field", "value", "expected"),
    [
        ("granted_at", None, Reason.INVALID_AUTHORIZATION),
        ("granted_at", NOW + SECOND, Reason.NOT_YET_VALID),
        ("granted_at", NOW.replace(tzinfo=None), Reason.INVALID_AUTHORIZATION),
        ("expires_at", NOW, Reason.INVALID_AUTHORIZATION),
        ("expires_at", "tomorrow", Reason.INVALID_AUTHORIZATION),
        ("authority_reference", None, Reason.INVALID_AUTHORIZATION),
        ("authority_reference", "  ", Reason.INVALID_AUTHORIZATION),
        ("evidence_reference", None, Reason.INVALID_AUTHORIZATION),
        ("permissions", frozenset(), Reason.INVALID_AUTHORIZATION),
        ("permissions", {PermissionScope.ACCESS}, Reason.INVALID_AUTHORIZATION),
        ("permissions", frozenset({"access"}), Reason.INVALID_AUTHORIZATION),
        ("revoked_at", NOW, Reason.AUTHORIZATION_REVOKED),
        ("reviewed_at", None, Reason.REVIEW_MISSING),
        ("reviewed_at", NOW + TICK, Reason.REVIEW_INVALID),
        ("reviewed_at", NOW.replace(tzinfo=None), Reason.REVIEW_INVALID),
        ("reviewed_at", "yesterday", Reason.REVIEW_INVALID),
        ("reviewed_at", NOW - 60 * SECOND + TICK, Reason.ALLOWED),
        ("reviewed_at", NOW - 60 * SECOND, Reason.REVIEW_OVERDUE),
        ("reviewed_at", NOW - 61 * SECOND, Reason.REVIEW_OVERDUE),
    ],
)
def test_authorization_and_review_fields(
    field: str, value: object, expected: Reason
) -> None:
    grant = APPROVED.model_copy(update={field: value})
    assert evaluate(authorization=grant).reason is expected


@pytest.mark.parametrize(
    ("at", "expected"),
    [
        (NOW + SECOND - TICK, Reason.ALLOWED),
        (NOW + SECOND, Reason.AUTHORIZATION_EXPIRED),
        (NOW + SECOND + TICK, Reason.AUTHORIZATION_EXPIRED),
    ],
)
def test_expiration_is_exclusive(at: datetime, expected: Reason) -> None:
    expiry = (NOW + SECOND).astimezone(OFFSET)
    grant = APPROVED.model_copy(update={"expires_at": expiry})
    assert evaluate(authorization=grant, at=at).reason is expected


def test_large_review_interval_without_content_age_gate() -> None:
    policy = SourceFreshnessPolicy(
        review_interval_seconds=10**30, max_content_age_seconds=1
    )
    source = SOURCE.model_copy(update={"freshness_policy": policy})
    grant = APPROVED.model_copy(
        update={"permissions": frozenset({PermissionScope.ACQUISITION})}
    )
    at = NOW + timedelta(days=365)
    decision = evaluate(source, grant, permission=PermissionScope.ACQUISITION, at=at)
    assert decision.allowed


class _FoldOffset(tzinfo):
    def utcoffset(self, dt: datetime | None) -> timedelta:
        return timedelta(hours=-5 if dt is not None and dt.fold else -4)

    def dst(self, dt: datetime | None) -> timedelta:
        return timedelta(hours=0 if dt is not None and dt.fold else 1)

    def tzname(self, dt: datetime | None) -> str:
        return "SyntheticFold"


def test_fold_uses_instant_order_and_elapsed_time() -> None:
    first = datetime(2026, 11, 1, 1, 30, tzinfo=_FoldOffset())
    second = first.replace(fold=1)
    grant = APPROVED.model_copy(
        update={"granted_at": first, "expires_at": second, "reviewed_at": first}
    )
    assert evaluate(authorization=grant, at=first).allowed
    decision = evaluate(authorization=grant, at=second)
    assert decision.reason is Reason.AUTHORIZATION_EXPIRED
    grant = grant.model_copy(update={"expires_at": None})
    assert evaluate(authorization=grant, at=second).reason is Reason.REVIEW_OVERDUE


@pytest.mark.parametrize(
    "at",
    [
        NOW.replace(tzinfo=None),
        NOW.replace(tzinfo=tzinfo()),  # type: ignore[abstract]
        datetime.min.replace(tzinfo=OFFSET),
    ],
)
def test_invalid_evaluation_time(at: datetime) -> None:
    assert evaluate(at=at).reason is Reason.INVALID_INPUT


@pytest.mark.parametrize(
    ("granted", "requested"),
    [
        (PermissionScope.ACCESS, PermissionScope.ACQUISITION),
        (PermissionScope.ACQUISITION, PermissionScope.STORAGE),
        (PermissionScope.ACCESS, PermissionScope.COMMERCIAL_USE),
    ],
)
def test_permissions_have_no_inheritance(
    granted: PermissionScope, requested: PermissionScope
) -> None:
    source = SOURCE.model_copy(update={"classification": DataClassification.PUBLIC})
    grant = APPROVED.model_copy(update={"permissions": frozenset({granted})})
    assert (
        evaluate(source, grant, permission=requested).reason is Reason.PERMISSION_DENIED
    )


def test_review_denial_precedes_permission_denial() -> None:
    grant = APPROVED.model_copy(update={"reviewed_at": None})
    decision = evaluate(authorization=grant, permission=PermissionScope.STORAGE)
    assert decision.reason is Reason.REVIEW_MISSING


@pytest.mark.parametrize("permission", ["access", "unknown", None, []])
def test_invalid_permission_input(permission: object) -> None:
    decision = evaluate(permission=permission)  # type: ignore[arg-type]
    assert decision.reason is Reason.INVALID_INPUT


def test_invalid_runtime_objects() -> None:
    assert evaluate(source={}).reason is Reason.INVALID_INPUT  # type: ignore[arg-type]
    decision = evaluate(authorization={})  # type: ignore[arg-type]
    assert decision.reason is Reason.INVALID_INPUT
    assert evaluate(scope={}).reason is Reason.INVALID_INPUT  # type: ignore[arg-type]
    assert evaluate(at=None).reason is Reason.INVALID_INPUT  # type: ignore[arg-type]


def test_unchecked_models_and_nested_scopes() -> None:
    incomplete_source = SourceRecord.model_construct()  # type: ignore[call-arg]
    assert evaluate(incomplete_source).reason is Reason.INVALID_INPUT
    incomplete = SourceAuthorization.model_construct(  # type: ignore[call-arg]
        source_id=SOURCE.source_id, scope=ORG, status=AuthorizationStatus.APPROVED
    )
    assert evaluate(authorization=incomplete).reason is Reason.INVALID_AUTHORIZATION
    bad_scope = TenantScope.model_construct(tenant_id=UUID(int=0))
    source = SOURCE.model_copy(update={"scope": bad_scope})
    grant = APPROVED.model_copy(update={"scope": bad_scope})
    assert evaluate(source).reason is Reason.INVALID_INPUT
    assert evaluate(scope=bad_scope).reason is Reason.INVALID_INPUT
    assert evaluate(authorization=grant).reason is Reason.INVALID_AUTHORIZATION
    source = SOURCE.model_copy(update={"classification": "public"})
    assert evaluate(source).reason is Reason.INVALID_INPUT


def test_decision_integrity_and_stable_reasons() -> None:
    expected = {
        "allowed",
        "invalid_input",
        "missing_authorization",
        "source_mismatch",
        "scope_mismatch",
        "classification_denied",
        "governance_incomplete",
        "status_denied",
        "invalid_authorization",
        "not_yet_valid",
        "authorization_expired",
        "authorization_revoked",
        "review_missing",
        "review_invalid",
        "review_overdue",
        "permission_denied",
    }
    assert {item.value for item in Reason} == expected
    for reason in Reason:
        assert AuthorizationDecision(reason).allowed is (reason.value == "allowed")
    first = evaluate()
    assert first == evaluate()
    with pytest.raises(FrozenInstanceError):
        first.reason = Reason.PERMISSION_DENIED  # type: ignore[misc]
