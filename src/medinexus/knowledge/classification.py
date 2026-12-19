"""Classification eligibility for knowledge engineering."""

from medinexus.knowledge.enums import DataClassification


def is_classification_eligible(classification: DataClassification) -> bool:
    """Check whether a classification passes the current knowledge policy gate.

    Callers must separately establish permission, source authenticity, privacy
    screening, publication approval, and retrieval authorization.
    """
    return (
        classification is DataClassification.PUBLIC
        or classification is DataClassification.SYNTHETIC
    )
