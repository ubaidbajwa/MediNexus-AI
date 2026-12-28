"""Project the existing FAQ concept encoder into pgvector's staging dimension."""

import re
from collections.abc import Iterable
from hashlib import sha256

from medinexus.knowledge.document_answers import _embed, _terms

_DIMENSIONS = 384
_VISITOR_PARAPHRASES = (
    (
        re.compile(
            r"help desk (?:(?:kahan|kidhar|kis taraf) hai|location bata dein)"
            r"|where (?:should|do) visitors go for the help desk"
            r"|help desk ka rasta bata (?:sakte hain|dein)"
        ),
        "help desk location",
    ),
    (
        re.compile(
            r"which floor is the appointment desk on"
            r"|appointment book karne wala counter kahan hai"
            r"|(?:appointment desk|booking counter) kis manzil par hai"
            r"|booking counter kahan hai"
            r"|which floor has the booking (?:desk|counter)"
            r"|booking (?:desk|counter) tak kaise (?:pohanchun|pahunchun)"
        ),
        "appointment desk",
    ),
    (
        re.compile(
            r"where do visitors collect their badges"
            r"|mehman ka pass kahan se milega"
            r"|visitor badge (?:kahan se lein|kidhar milega)"
            r"|visitor pass kahan"
            r"|where (?:do|can) i collect a visitor (?:pass|badge)"
            r"|mehma{1,2}non ko visitor pass kahan milta hai"
        ),
        "visitor badges",
    ),
)


def normalize_pilot_question(question: str) -> str:
    """Normalize complete visitor paraphrases without dropping extra context."""
    normalized = " ".join(question.casefold().split()).rstrip("?.!").rstrip()
    for pattern, heading in _VISITOR_PARAPHRASES:
        if pattern.fullmatch(normalized):
            return heading
    return question


def concept_vector(concepts: Iterable[str]) -> list[int]:
    vector = [0] * _DIMENSIONS
    for concept in concepts:
        digest = sha256(concept.encode()).digest()
        vector[int.from_bytes(digest[:2]) % _DIMENSIONS] += 1
    return vector


def query_vector(question: str) -> list[int]:
    return concept_vector(_embed(_terms(question)))
