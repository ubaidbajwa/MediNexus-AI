"""Structural lifecycle rules for knowledge records."""

from enum import StrEnum
from typing import Final


class KnowledgeLifecycleStatus(StrEnum):
    """Stable lifecycle states for knowledge records."""

    STAGED = "staged"
    APPROVED = "approved"
    PUBLISHED = "published"
    SUPERSEDED = "superseded"
    REJECTED = "rejected"
    REVOKED = "revoked"


_ALLOWED_TRANSITIONS: Final = frozenset(
    {
        (KnowledgeLifecycleStatus.STAGED, KnowledgeLifecycleStatus.APPROVED),
        (KnowledgeLifecycleStatus.STAGED, KnowledgeLifecycleStatus.REJECTED),
        (KnowledgeLifecycleStatus.STAGED, KnowledgeLifecycleStatus.REVOKED),
        (KnowledgeLifecycleStatus.APPROVED, KnowledgeLifecycleStatus.PUBLISHED),
        (KnowledgeLifecycleStatus.APPROVED, KnowledgeLifecycleStatus.REJECTED),
        (KnowledgeLifecycleStatus.APPROVED, KnowledgeLifecycleStatus.REVOKED),
        (KnowledgeLifecycleStatus.PUBLISHED, KnowledgeLifecycleStatus.SUPERSEDED),
        (KnowledgeLifecycleStatus.PUBLISHED, KnowledgeLifecycleStatus.REVOKED),
        (KnowledgeLifecycleStatus.SUPERSEDED, KnowledgeLifecycleStatus.REVOKED),
    }
)


def is_lifecycle_transition_allowed(
    current: KnowledgeLifecycleStatus, target: KnowledgeLifecycleStatus
) -> bool:
    """Check structural eligibility for an exact pair of lifecycle states.

    Callers must verify trusted authorization, review evidence, privacy screening,
    and applicable publication prerequisites. Release rollback must also preserve
    current authorization and revocation restrictions.
    """
    return (
        type(current) is KnowledgeLifecycleStatus
        and type(target) is KnowledgeLifecycleStatus
        and (current, target) in _ALLOWED_TRANSITIONS
    )
