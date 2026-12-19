"""Regression tests for the complete knowledge lifecycle transition matrix."""

import pytest

from medinexus.knowledge.enums import AuthorizationStatus
from medinexus.knowledge.lifecycle import (
    KnowledgeLifecycleStatus,
    is_lifecycle_transition_allowed,
)

EXPECTED_TARGETS: dict[str, frozenset[str]] = {
    "staged": frozenset({"approved", "rejected", "revoked"}),
    "approved": frozenset({"published", "rejected", "revoked"}),
    "published": frozenset({"superseded", "revoked"}),
    "superseded": frozenset({"revoked"}),
    "rejected": frozenset(),
    "revoked": frozenset(),
}


def test_stable_lifecycle_enum_values() -> None:
    members = KnowledgeLifecycleStatus.__members__
    assert {name: status.value for name, status in members.items()} == {
        value.upper(): value for value in EXPECTED_TARGETS
    }


@pytest.mark.parametrize("current", list(KnowledgeLifecycleStatus))
@pytest.mark.parametrize("target", list(KnowledgeLifecycleStatus))
def test_complete_transition_matrix(
    current: KnowledgeLifecycleStatus, target: KnowledgeLifecycleStatus
) -> None:
    expected = target.value in EXPECTED_TARGETS[current.value]
    assert is_lifecycle_transition_allowed(current, target) is expected


@pytest.mark.parametrize(
    "value",
    ["unknown", "staged", "approved", AuthorizationStatus.APPROVED, None, 1, []],
)
def test_invalid_transition_states_fail_closed(value: object) -> None:
    assert not is_lifecycle_transition_allowed(
        value,  # type: ignore[arg-type]
        KnowledgeLifecycleStatus.APPROVED,
    )
    assert not is_lifecycle_transition_allowed(
        KnowledgeLifecycleStatus.STAGED,
        value,  # type: ignore[arg-type]
    )
