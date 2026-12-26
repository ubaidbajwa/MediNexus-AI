"""Exercise knowledge contracts together using deterministic synthetic records."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import UUID

import pytest
from pydantic import BaseModel

from medinexus.core.resource_config import ResourceLimits
from medinexus.knowledge.authorization import (
    AuthorizationDecisionReason,
    evaluate_source_authorization,
)
from medinexus.knowledge.classification import is_classification_eligible
from medinexus.knowledge.documents import (
    ContentFingerprint,
    DocumentFormat,
    DocumentRecord,
    DocumentVersion,
)
from medinexus.knowledge.enums import (
    AuthorizationStatus,
    DataClassification,
    PermissionScope,
    SourceType,
)
from medinexus.knowledge.freshness import SourceFreshnessPolicy
from medinexus.knowledge.identity import FacilityIdentity, TenantIdentity, TenantScope
from medinexus.knowledge.lifecycle import (
    KnowledgeLifecycleStatus,
    is_lifecycle_transition_allowed,
)
from medinexus.knowledge.permissions import SourceAuthorization
from medinexus.knowledge.sources import SourceRecord, has_complete_governance_metadata
from medinexus.knowledge.visitor_faq import answer_visitor_hours

Reason = AuthorizationDecisionReason
Permission = PermissionScope
NOW = datetime(2026, 1, 1, 12, tzinfo=UTC)
TENANT_A = TenantIdentity(tenant_id=UUID(int=1), display_name="Synthetic tenant A")
TENANT_B = TenantIdentity(tenant_id=UUID(int=2), display_name="Synthetic tenant B")
FACILITY_A = FacilityIdentity(
    tenant_id=TENANT_A.tenant_id, facility_id=UUID(int=3), display_name="Facility A"
)
FACILITY_B = FacilityIdentity(
    tenant_id=TENANT_A.tenant_id, facility_id=UUID(int=4), display_name="Facility B"
)
ORG_A = TenantScope(tenant_id=TENANT_A.tenant_id)
ORG_B = TenantScope(tenant_id=TENANT_B.tenant_id)
SCOPE_A = TenantScope(
    tenant_id=FACILITY_A.tenant_id, facility_id=FACILITY_A.facility_id
)
SCOPE_B = TenantScope(
    tenant_id=FACILITY_B.tenant_id, facility_id=FACILITY_B.facility_id
)
POLICY = SourceFreshnessPolicy(
    review_interval_seconds=3_600, max_content_age_seconds=600
)
FINGERPRINT = ContentFingerprint(sha256="ab" * 32, size_bytes=32)


def test_synthetic_visitor_faq_citation_and_fallbacks(
    facility_source: SourceRecord,
) -> None:
    data = b"Visiting hours: 10:00-12:00 and 17:00-19:00"
    source = facility_source.model_copy(
        update={
            "source_type": SourceType.SYNTHETIC,
            "classification": DataClassification.SYNTHETIC,
        }
    )
    document = DocumentRecord(
        document_id=UUID(int=91),
        source_id=source.source_id,
        scope=source.scope,
        title="Fictional Hospital Visitor FAQ",
        document_format=DocumentFormat.TEXT,
        classification=DataClassification.SYNTHETIC,
    )
    version = DocumentVersion(
        version_id=UUID(int=92),
        document_id=document.document_id,
        source_id=source.source_id,
        scope=source.scope,
        version_number=1,
        classification=DataClassification.SYNTHETIC,
        content_fingerprint=ContentFingerprint(
            sha256=sha256(data).hexdigest(), size_bytes=len(data)
        ),
        acquired_at=NOW,
    )
    grant = _approved(source, Permission.EXTRACTION, Permission.DISPLAY)

    def ask(
        question: str,
        *,
        scope: TenantScope = SCOPE_A,
        authorization: SourceAuthorization = grant,
        time: datetime = NOW,
        evidence: bytes = data,
    ):
        return answer_visitor_hours(
            question,
            evidence,
            source=source,
            authorization=authorization,
            document=document,
            version=version,
            trusted_scope=scope,
            evaluation_time=time,
            limits=ResourceLimits(),
        )

    answer = ask("Visiting hours kya hain?")
    assert answer is not None
    assert answer.windows == ("10:00-12:00", "17:00-19:00")
    assert (answer.citation_title, answer.citation_section) == (
        document.title,
        "Visiting hours",
    )
    assert (answer.source_id, answer.document_id, answer.version_id) == (
        source.source_id,
        document.document_id,
        version.version_id,
    )
    assert answer.content_fingerprint == version.content_fingerprint
    assert ask("What are the visiting hours?") == answer
    assert ask("What are the ICU visiting hours?") is None
    assert ask("Visiting hours?", scope=ORG_B) is None
    assert (
        ask("Visiting hours?", authorization=_approved(source, Permission.EXTRACTION))
        is None
    )
    assert ask("Visiting hours?", time=NOW + timedelta(seconds=600)) is None
    assert ask("Visiting hours?", evidence=data.replace(b"10:00", b"11:00")) is None


@pytest.fixture
def organization_source() -> SourceRecord:
    return SourceRecord(
        source_id=UUID(int=5),
        scope=ORG_A,
        source_type=SourceType.WEBSITE,
        classification=DataClassification.PUBLIC,
        display_name="Synthetic source",
        canonical_url="https://example.org/knowledge",
        review_owner_id=UUID(int=6),
        freshness_policy=POLICY,
    )


@pytest.fixture
def facility_source(organization_source: SourceRecord) -> SourceRecord:
    return SourceRecord.model_validate(
        {**organization_source.model_dump(), "source_id": UUID(int=7), "scope": SCOPE_A}
    )


def _approved(
    source: SourceRecord, *permissions: PermissionScope
) -> SourceAuthorization:
    return SourceAuthorization(
        authorization_id=UUID(int=8),
        source_id=source.source_id,
        scope=source.scope,
        status=AuthorizationStatus.APPROVED,
        permissions=frozenset(permissions),
        authority_reference="synthetic-authority",
        evidence_reference="synthetic-evidence",
        granted_at=NOW - timedelta(days=1),
        expires_at=NOW + timedelta(hours=2),
        reviewed_at=NOW - timedelta(minutes=10),
    )


@pytest.fixture
def approved(facility_source: SourceRecord) -> SourceAuthorization:
    return _approved(facility_source, Permission.ACCESS, Permission.ACQUISITION)


@pytest.fixture
def document(facility_source: SourceRecord) -> DocumentRecord:
    return DocumentRecord(
        document_id=UUID(int=9),
        source_id=facility_source.source_id,
        scope=facility_source.scope,
        title="Synthetic reference",
        document_format=DocumentFormat.HTML,
        classification=facility_source.classification,
    )


@pytest.fixture
def version(document: DocumentRecord) -> DocumentVersion:
    return DocumentVersion(
        version_id=UUID(int=10),
        document_id=document.document_id,
        source_id=document.source_id,
        scope=document.scope,
        classification=document.classification,
        version_number=1,
        content_fingerprint=FINGERPRINT,
        acquired_at=NOW - timedelta(minutes=30),
    )


def _round_trip[ModelT: BaseModel](record: ModelT) -> ModelT:
    restored = type(record).model_validate_json(record.model_dump_json())
    assert restored == record
    return restored


def test_coherent_contracts_preserve_behavior_after_json_round_trip(
    facility_source: SourceRecord,
    approved: SourceAuthorization,
    document: DocumentRecord,
    version: DocumentVersion,
) -> None:
    original = evaluate_source_authorization(
        facility_source, approved, SCOPE_A, Permission.ACQUISITION, NOW
    )
    assert original.allowed
    assert original.reason is Reason.ALLOWED

    source = _round_trip(facility_source)
    authorization = _round_trip(approved)
    doc = _round_trip(document)
    revision = _round_trip(version)
    tenant = _round_trip(TENANT_A)
    facility = _round_trip(FACILITY_A)
    scope = _round_trip(SCOPE_A)
    assert source.source_id == authorization.source_id
    assert source.source_id == doc.source_id == revision.source_id
    assert doc.document_id == revision.document_id
    assert source.scope == authorization.scope == doc.scope == revision.scope == scope
    assert scope.tenant_id == tenant.tenant_id == facility.tenant_id
    assert scope.facility_id == facility.facility_id
    assert source.classification is doc.classification is revision.classification
    assert doc.document_format is DocumentFormat.HTML
    assert authorization.status is AuthorizationStatus.APPROVED
    assert isinstance(authorization.permissions, frozenset)
    assert authorization.permissions == {Permission.ACCESS, Permission.ACQUISITION}
    assert revision.content_fingerprint == _round_trip(FINGERPRINT)
    assert revision.acquired_at.utcoffset() == timedelta(0)
    assert authorization.reviewed_at is not None
    assert authorization.reviewed_at.utcoffset() == timedelta(0)
    assert is_classification_eligible(source.classification)
    assert has_complete_governance_metadata(source)
    assert source.freshness_policy == _round_trip(POLICY)
    assert is_lifecycle_transition_allowed(
        KnowledgeLifecycleStatus.STAGED, KnowledgeLifecycleStatus.APPROVED
    )
    restored_decision = evaluate_source_authorization(
        source, authorization, scope, Permission.ACQUISITION, NOW
    )
    assert restored_decision == original


def test_authorization_for_another_source_is_denied(
    organization_source: SourceRecord, facility_source: SourceRecord
) -> None:
    other_source = facility_source.model_copy(update={"scope": ORG_A})
    grant = _approved(organization_source, Permission.ACCESS)
    assert (
        evaluate_source_authorization(
            other_source, grant, ORG_A, Permission.ACCESS, NOW
        ).reason
        is Reason.SOURCE_MISMATCH
    )


def test_tenant_isolation_with_matching_permissions(
    organization_source: SourceRecord,
) -> None:
    grant_a = _approved(organization_source, Permission.ACCESS)
    source_b = organization_source.model_copy(update={"scope": ORG_B})
    grant_b = _approved(source_b, Permission.ACCESS)
    # Keep the source ID and permission equal to isolate the tenant boundary.
    assert evaluate_source_authorization(
        source_b, grant_b, ORG_B, Permission.ACCESS, NOW
    ).allowed
    assert (
        evaluate_source_authorization(
            source_b, grant_a, ORG_B, Permission.ACCESS, NOW
        ).reason
        is Reason.SCOPE_MISMATCH
    )
    assert (
        evaluate_source_authorization(
            organization_source, grant_a, ORG_B, Permission.ACCESS, NOW
        ).reason
        is Reason.SCOPE_MISMATCH
    )


def test_same_facility_identifier_does_not_cross_tenants(
    facility_source: SourceRecord, approved: SourceAuthorization
) -> None:
    untrusted_match = TenantScope(
        tenant_id=TENANT_B.tenant_id, facility_id=FACILITY_A.facility_id
    )
    assert (
        evaluate_source_authorization(
            facility_source, approved, untrusted_match, Permission.ACCESS, NOW
        ).reason
        is Reason.SCOPE_MISMATCH
    )


@pytest.mark.parametrize(
    ("source_scope", "grant_scope"),
    [(SCOPE_B, SCOPE_A), (SCOPE_A, ORG_A), (ORG_A, SCOPE_A)],
)
def test_scope_does_not_inherit_facility_access(
    facility_source: SourceRecord, source_scope: TenantScope, grant_scope: TenantScope
) -> None:
    source = facility_source.model_copy(update={"scope": source_scope})
    matching = _approved(source, Permission.ACCESS)
    mismatched = matching.model_copy(update={"scope": grant_scope})
    assert evaluate_source_authorization(
        source, matching, source_scope, Permission.ACCESS, NOW
    ).allowed
    assert (
        evaluate_source_authorization(
            source, mismatched, source_scope, Permission.ACCESS, NOW
        ).reason
        is Reason.SCOPE_MISMATCH
    )


def test_classification_governance_and_lifecycle_cannot_replace_authorization(
    organization_source: SourceRecord,
) -> None:
    assert is_classification_eligible(organization_source.classification)
    assert has_complete_governance_metadata(organization_source)
    assert is_lifecycle_transition_allowed(
        KnowledgeLifecycleStatus.APPROVED, KnowledgeLifecycleStatus.PUBLISHED
    )
    assert (
        evaluate_source_authorization(
            organization_source, None, ORG_A, Permission.DISPLAY, NOW
        ).reason
        is Reason.MISSING_AUTHORIZATION
    )


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        (
            {"classification": DataClassification.RESTRICTED},
            Reason.CLASSIFICATION_DENIED,
        ),
        ({"review_owner_id": None}, Reason.GOVERNANCE_INCOMPLETE),
    ],
)
def test_approved_record_cannot_bypass_source_gates(
    facility_source: SourceRecord,
    approved: SourceAuthorization,
    changes: dict[str, object],
    expected: AuthorizationDecisionReason,
) -> None:
    source = SourceRecord.model_validate({**facility_source.model_dump(), **changes})
    assert (
        evaluate_source_authorization(
            source, approved, SCOPE_A, Permission.ACCESS, NOW
        ).reason
        is expected
    )


@pytest.mark.parametrize(
    ("first", "second"),
    [
        (Permission.ACCESS, Permission.ACQUISITION),
        (Permission.ACQUISITION, Permission.STORAGE),
        (Permission.EXTRACTION, Permission.INDEXING),
        (Permission.DISPLAY, Permission.COMMERCIAL_USE),
    ],
)
def test_example_operations_require_every_requested_permission(
    facility_source: SourceRecord, first: PermissionScope, second: PermissionScope
) -> None:
    required = (first, second)
    for granted, expected in (
        ((first, second), (True, True)),
        ((first,), (True, False)),
        ((second,), (False, True)),
    ):
        authorization = _approved(facility_source, *granted)
        decisions = tuple(
            evaluate_source_authorization(
                facility_source, authorization, SCOPE_A, permission, NOW
            )
            for permission in required
        )
        assert tuple(decision.allowed for decision in decisions) == expected
        assert all(decision.allowed for decision in decisions) is all(expected)


def test_external_processing_requires_a_separate_permission(
    facility_source: SourceRecord, approved: SourceAuthorization
) -> None:
    assert (
        evaluate_source_authorization(
            facility_source, approved, SCOPE_A, Permission.EXTERNAL_PROCESSING, NOW
        ).reason
        is Reason.PERMISSION_DENIED
    )
    external_only = _approved(facility_source, Permission.EXTERNAL_PROCESSING)
    assert evaluate_source_authorization(
        facility_source, external_only, SCOPE_A, Permission.EXTERNAL_PROCESSING, NOW
    ).allowed
    assert (
        evaluate_source_authorization(
            facility_source, external_only, SCOPE_A, Permission.ACQUISITION, NOW
        ).reason
        is Reason.PERMISSION_DENIED
    )


def test_newly_supplied_revocation_overrides_prior_allow(
    facility_source: SourceRecord, approved: SourceAuthorization
) -> None:
    previous = evaluate_source_authorization(
        facility_source, approved, SCOPE_A, Permission.ACQUISITION, NOW
    )
    assert previous.allowed
    # Supply a replacement explicitly. Record lookup and cache behavior are external.
    revoked = SourceAuthorization.model_validate(
        {
            **approved.model_dump(),
            "status": AuthorizationStatus.REVOKED,
            "revoked_at": NOW,
        }
    )
    current = evaluate_source_authorization(
        facility_source, revoked, SCOPE_A, Permission.ACQUISITION, NOW
    )
    assert not current.allowed
    assert current.reason is Reason.AUTHORIZATION_REVOKED
    assert previous.allowed


def test_expiration_is_independent_of_fresh_review_and_recent_content(
    facility_source: SourceRecord,
    approved: SourceAuthorization,
    version: DocumentVersion,
) -> None:
    recent_version = version.model_copy(
        update={"acquired_at": NOW - timedelta(seconds=1)}
    )
    assert recent_version.source_id == facility_source.source_id
    content_age = NOW - recent_version.acquired_at
    assert content_age < timedelta(seconds=POLICY.max_content_age_seconds)
    expired = SourceAuthorization.model_validate(
        {**approved.model_dump(), "expires_at": NOW}
    )
    assert (
        evaluate_source_authorization(
            facility_source, expired, SCOPE_A, Permission.ACQUISITION, NOW
        ).reason
        is Reason.AUTHORIZATION_EXPIRED
    )


def test_reacquisition_ignores_content_age_but_requires_current_review(
    facility_source: SourceRecord,
    approved: SourceAuthorization,
    version: DocumentVersion,
) -> None:
    assert version.source_id == facility_source.source_id
    assert NOW - version.acquired_at > timedelta(seconds=POLICY.max_content_age_seconds)
    assert evaluate_source_authorization(
        facility_source, approved, SCOPE_A, Permission.ACQUISITION, NOW
    ).allowed
    overdue = SourceAuthorization.model_validate(
        {
            **approved.model_dump(),
            "reviewed_at": NOW - timedelta(seconds=POLICY.review_interval_seconds),
        }
    )
    assert (
        evaluate_source_authorization(
            facility_source, overdue, SCOPE_A, Permission.ACQUISITION, NOW
        ).reason
        is Reason.REVIEW_OVERDUE
    )
