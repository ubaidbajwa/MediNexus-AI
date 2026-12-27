"""Project the existing FAQ concept encoder into pgvector's staging dimension."""

from collections.abc import Iterable
from hashlib import sha256

from medinexus.knowledge.document_answers import _embed, _terms

_DIMENSIONS = 384


def concept_vector(concepts: Iterable[str]) -> list[int]:
    vector = [0] * _DIMENSIONS
    for concept in concepts:
        digest = sha256(concept.encode()).digest()
        vector[int.from_bytes(digest[:2]) % _DIMENSIONS] += 1
    return vector


def query_vector(question: str) -> list[int]:
    return concept_vector(_embed(_terms(question)))
