"""Regression tests for source-specific freshness requirements."""

import pytest
from pydantic import ValidationError

from medinexus.knowledge.freshness import SourceFreshnessPolicy

POLICY = {"review_interval_seconds": 120, "max_content_age_seconds": 60}


def test_valid_policy_is_frozen_and_round_trips_json() -> None:
    policy = SourceFreshnessPolicy.model_validate(POLICY)
    assert policy.model_dump(mode="json") == POLICY

    with pytest.raises(ValidationError) as error:
        policy.review_interval_seconds = 1  # type: ignore[misc]
    assert error.value.errors()[0]["type"] == "frozen_instance"
    assert SourceFreshnessPolicy.model_validate_json(policy.model_dump_json()) == policy


@pytest.mark.parametrize("field", list(POLICY))
@pytest.mark.parametrize("value", [True, "1", 1.0, 0, -1])
def test_durations_require_strict_positive_integers(field: str, value: object) -> None:
    with pytest.raises(ValidationError) as error:
        SourceFreshnessPolicy.model_validate({**POLICY, field: value})
    assert error.value.errors()[0]["loc"] == (field,)


@pytest.mark.parametrize("field", list(POLICY))
def test_missing_durations_are_rejected(field: str) -> None:
    payload = {**POLICY}
    del payload[field]
    with pytest.raises(ValidationError, match="Field required"):
        SourceFreshnessPolicy.model_validate(payload)


def test_unexpected_policy_field_is_rejected() -> None:
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        SourceFreshnessPolicy.model_validate({**POLICY, "unexpected": 1})
