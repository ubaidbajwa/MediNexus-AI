"""Evaluate source permissions against trusted application records."""

from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID

from pydantic import ValidationError

from medinexus.knowledge.classification import is_classification_eligible
from medinexus.knowledge.enums import AuthorizationStatus, PermissionScope
from medinexus.knowledge.identity import TenantScope
from medinexus.knowledge.permissions import SourceAuthorization
from medinexus.knowledge.sources import SourceRecord, has_complete_governance_metadata


class AuthorizationDecisionReason(StrEnum):
    """Stable internal decision codes for trusted callers."""

    ALLOWED = "allowed"
    INVALID_INPUT = "invalid_input"
    MISSING_AUTHORIZATION = "missing_authorization"
    SOURCE_MISMATCH = "source_mismatch"
    SCOPE_MISMATCH = "scope_mismatch"
    CLASSIFICATION_DENIED = "classification_denied"
    GOVERNANCE_INCOMPLETE = "governance_incomplete"
    STATUS_DENIED = "status_denied"
    INVALID_AUTHORIZATION = "invalid_authorization"
    NOT_YET_VALID = "not_yet_valid"
    AUTHORIZATION_EXPIRED = "authorization_expired"
    AUTHORIZATION_REVOKED = "authorization_revoked"
    REVIEW_MISSING = "review_missing"
    REVIEW_INVALID = "review_invalid"
    REVIEW_OVERDUE = "review_overdue"
    PERMISSION_DENIED = "permission_denied"


@dataclass(frozen=True, slots=True)
class AuthorizationDecision:
    """A decision whose allow flag is derived from its reason."""

    reason: AuthorizationDecisionReason

    def __post_init__(self) -> None:
        if type(self.reason) is not AuthorizationDecisionReason:
            raise ValueError("Expected an authorization decision reason.")

    @property
    def allowed(self) -> bool:
        return self.reason is AuthorizationDecisionReason.ALLOWED


def _utc_timestamp(value: object) -> datetime | None:
    if type(value) is not datetime:
        return None
    try:
        offset = value.utcoffset()
        if offset is None:
            return None
        return (value.replace(tzinfo=None) - offset).replace(tzinfo=UTC)
    except (NotImplementedError, OverflowError, TypeError, ValueError):
        return None


def _validate_scope(value: object) -> TenantScope:
    if type(value) is not TenantScope:
        raise ValueError("Expected a tenant scope.")
    return TenantScope.model_validate(vars(value), strict=True)


def _decision_reason(
    source: SourceRecord,
    authorization: SourceAuthorization | None,
    trusted_scope: TenantScope,
    required_permission: PermissionScope,
    evaluation_time: datetime,
) -> AuthorizationDecisionReason:
    reason = AuthorizationDecisionReason
    now = _utc_timestamp(evaluation_time)
    if (
        type(source) is not SourceRecord
        or type(required_permission) is not PermissionScope
        or now is None
    ):
        return reason.INVALID_INPUT
    try:
        source_fields = vars(source)
        caller_scope = _validate_scope(trusted_scope)
        source_scope = _validate_scope(source_fields.get("scope"))
        # Validate source structure independently of the later governance gate.
        validated_source = SourceRecord.model_validate(
            {
                **source_fields,
                "scope": source_scope,
                "review_owner_id": None,
                "freshness_policy": None,
            },
            strict=True,
        )
    except ValueError:
        return reason.INVALID_INPUT

    if authorization is None:
        return reason.MISSING_AUTHORIZATION
    if type(authorization) is not SourceAuthorization:
        return reason.INVALID_INPUT
    fields = vars(authorization)
    source_id = fields.get("source_id")
    if type(source_id) is not UUID or source_id.int == 0:
        return reason.INVALID_AUTHORIZATION
    try:
        authorization_scope = _validate_scope(fields.get("scope"))
    except ValueError:
        return reason.INVALID_AUTHORIZATION
    if source_id != validated_source.source_id:
        return reason.SOURCE_MISMATCH
    if authorization_scope != source_scope or caller_scope != source_scope:
        return reason.SCOPE_MISMATCH
    if not is_classification_eligible(validated_source.classification):
        return reason.CLASSIFICATION_DENIED

    if not has_complete_governance_metadata(source):
        return reason.GOVERNANCE_INCOMPLETE
    policy = source.freshness_policy
    if policy is None:
        return reason.GOVERNANCE_INCOMPLETE

    status = fields.get("status")
    if status is AuthorizationStatus.REVOKED:
        return reason.AUTHORIZATION_REVOKED
    if status is not AuthorizationStatus.APPROVED:
        return reason.STATUS_DENIED
    if fields.get("revoked_at") is not None:
        return reason.AUTHORIZATION_REVOKED

    permissions = fields.get("permissions")
    if type(permissions) is not frozenset or any(
        type(permission) is not PermissionScope for permission in permissions
    ):
        return reason.INVALID_AUTHORIZATION
    granted = _utc_timestamp(fields.get("granted_at"))
    raw_expiry = fields.get("expires_at")
    expires = _utc_timestamp(raw_expiry)
    if granted is None or (raw_expiry is not None and expires is None):
        return reason.INVALID_AUTHORIZATION
    try:
        validated = SourceAuthorization.model_validate(
            {
                **fields,
                "scope": authorization_scope,
                "granted_at": granted,
                "expires_at": expires,
                # Review is validated separately, with its own reason codes.
                "reviewed_at": None,
            },
            strict=True,
        )
    except ValidationError:
        return reason.INVALID_AUTHORIZATION
    if now < granted:
        return reason.NOT_YET_VALID
    if expires is not None and now >= expires:
        return reason.AUTHORIZATION_EXPIRED

    raw_review = fields.get("reviewed_at")
    if raw_review is None:
        return reason.REVIEW_MISSING
    reviewed = _utc_timestamp(raw_review)
    if reviewed is None or reviewed > now:
        return reason.REVIEW_INVALID
    age = now - reviewed
    # Compare whole elapsed seconds exactly against the integer interval.
    if age.days * 86_400 + age.seconds >= policy.review_interval_seconds:
        return reason.REVIEW_OVERDUE
    if required_permission not in validated.permissions:
        return reason.PERMISSION_DENIED
    return reason.ALLOWED


def evaluate_source_authorization(
    source: SourceRecord,
    authorization: SourceAuthorization | None,
    trusted_scope: TenantScope,
    required_permission: PermissionScope,
    evaluation_time: datetime,
) -> AuthorizationDecision:
    """Evaluate one permission using authoritative application-side inputs.

    Callers must authenticate the caller, resolve scope and facility ownership,
    verify review evidence and reviewer authority, and supply current authentic
    records and a trusted evaluation time. Check every permission an operation
    requires. Keep decision reasons internal.

    The first denial wins: input and record identity, source and scope match,
    classification, governance, approval and revocation, grant and expiration,
    review freshness, then permission. Publication and retrieval require separate
    content freshness, lifecycle, provenance, privacy, and release checks.
    """
    return AuthorizationDecision(
        _decision_reason(
            source, authorization, trusted_scope, required_permission, evaluation_time
        )
    )
