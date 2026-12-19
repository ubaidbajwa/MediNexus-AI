"""Regression tests for the knowledge classification policy gate."""

from uuid import UUID

import pytest

from medinexus.knowledge.classification import is_classification_eligible
from medinexus.knowledge.enums import (
    AuthorizationStatus,
    DataClassification,
    SourceType,
)
from medinexus.knowledge.identity import TenantScope
from medinexus.knowledge.permissions import SourceAuthorization
from medinexus.knowledge.sources import SourceRecord


@pytest.mark.parametrize("classification", list(DataClassification))
def test_classification_eligibility(classification: DataClassification) -> None:
    expected = classification.value in {"public", "synthetic"}
    assert is_classification_eligible(classification) is expected


@pytest.mark.parametrize(
    "value", ["unknown", "public", "synthetic", SourceType.SYNTHETIC, None, 1, True, []]
)
def test_invalid_classifications_fail_closed(value: object) -> None:
    assert is_classification_eligible(value) is False  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "classification", [DataClassification.PUBLIC, DataClassification.SYNTHETIC]
)
def test_eligibility_does_not_grant_permissions(
    classification: DataClassification,
) -> None:
    source = SourceRecord(
        source_id=UUID(int=1),
        scope=TenantScope(tenant_id=UUID(int=2)),
        source_type=SourceType.DOCUMENT,
        classification=classification,
        display_name="Synthetic policy fixture",
    )
    authorization = SourceAuthorization(
        authorization_id=UUID(int=3),
        source_id=source.source_id,
        scope=source.scope,
    )

    assert is_classification_eligible(source.classification)
    assert authorization.status is AuthorizationStatus.PENDING
    assert not authorization.permissions
