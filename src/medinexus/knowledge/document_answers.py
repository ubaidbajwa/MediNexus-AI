"""Conservative keyword and concept-embedding retrieval for local FAQs."""

import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from math import isfinite, sqrt

from medinexus.knowledge.grounded_generation import AnswerLanguage, approved_wording

_WORD = re.compile(r"[^\W_]+")
_HEADING = re.compile(r"[\w][\w /&()-]{1,79}")
_STOP_WORDS = frozenset(
    "a an are at can could do does for how i in is it me of on please tell the "
    "to what when where which with you".split()
)
_MAX_CHUNKS = 32
_MAX_TEXT_CHARS = 500
_SEMANTIC_FILLERS = frozenset({"find", "get", "go", "located", "pick", "should", "up"})
_CONCEPTS = {
    "booking": "appointment",
    "counter": "desk",
    "guest": "visitor",
    "guests": "visitor",
    "visitors": "visitor",
    "badges": "badge",
    "pass": "badge",
    "passes": "badge",
}
_MIN_SIMILARITY = 0.75
_DENSE_MIN_SIMILARITY = 0.80
_DENSE_MIN_CORROBORATED_SIMILARITY = 0.75
_DENSE_MIN_MARGIN = 0.01
_CONCEPT_AGREEMENT_BONUS = 0.06
_REQUIRED_CONCEPTS = frozenset(
    {
        "appointment",
        "badge",
        "cafeteria",
        "emergency",
        "icu",
        "paediatric",
        "parking",
        "pediatric",
        "staff",
    }
)
PassageScorer = Callable[[str, tuple[str, ...]], tuple[float, ...]]


def _terms(text: str) -> set[str]:
    return set(_WORD.findall(text.casefold())) - _STOP_WORDS


def _embed(terms: set[str]) -> frozenset[str]:
    """Encode a binary sparse vector in a small curated concept space."""
    return frozenset(_CONCEPTS.get(term, term) for term in terms - _SEMANTIC_FILLERS)


@dataclass(frozen=True, slots=True)
class DocumentChunk:
    heading: str
    text: str
    page: int | None
    embedding: frozenset[str] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "embedding", _embed(_terms(self.heading)))


def build_chunks(lines: Iterable[tuple[str, int | None]]) -> tuple[DocumentChunk, ...]:
    """Index labeled administrative passages, preserving each page anchor."""
    chunks: list[DocumentChunk] = []
    previous_position = -2
    for position, (raw, page) in enumerate(lines):
        heading, separator, value = raw.strip().partition(":")
        text = " ".join(value.split())
        if separator and heading.casefold() == "roman urdu":
            if position == previous_position + 1 and chunks[-1].page == page and text:
                previous = chunks[-1]
                bilingual = f"{previous.text} || {text}"
                if " || " not in previous.text and len(bilingual) <= _MAX_TEXT_CHARS:
                    chunks[-1] = DocumentChunk(previous.heading, bilingual, page)
            continue
        if (
            separator
            and _HEADING.fullmatch(heading)
            and 0 < len(text) <= _MAX_TEXT_CHARS
        ):
            chunks.append(DocumentChunk(heading, text, page))
            previous_position = position
        if len(chunks) > _MAX_CHUNKS:
            return ()
    return tuple(chunks)


def retrieve_passage(
    question: str,
    chunks: tuple[DocumentChunk, ...],
    *,
    scorer: PassageScorer | None = None,
    language: AnswerLanguage = "en",
    passage_context: Mapping[str, str] | None = None,
) -> DocumentChunk | None:
    """Prefer keyword evidence, then compare local concept embeddings."""
    terms = _terms(question)
    if len(terms) < 2:
        return None
    best: DocumentChunk | None = None
    best_distance: int | None = None
    for chunk in chunks:
        heading_terms = _terms(chunk.heading)
        if not terms <= heading_terms:
            continue
        distance = len(heading_terms - terms)
        if best_distance is None or distance < best_distance:
            best, best_distance = chunk, distance
        elif distance == best_distance:
            best = None
    if best_distance is not None:
        return best
    if scorer is not None:
        return _dense_passage(
            question, terms, chunks, scorer, language, passage_context
        )
    return _semantic_passage(_embed(terms), chunks)


def _dense_passage(
    question: str,
    terms: set[str],
    chunks: tuple[DocumentChunk, ...],
    scorer: PassageScorer,
    language: AnswerLanguage,
    passage_context: Mapping[str, str] | None,
) -> DocumentChunk | None:
    query = _embed(terms)
    required = query & _REQUIRED_CONCEPTS
    candidates = tuple(chunk for chunk in chunks if required <= chunk.embedding)
    if not candidates:
        return None
    english = tuple(approved_wording(chunk.text, "en") for chunk in candidates)
    wordings = [english]
    if language == "ur-Latn":
        roman_urdu = tuple(
            approved_wording(chunk.text, language) for chunk in candidates
        )
        if any(roman_urdu):
            wordings.append(
                tuple(
                    roman or en for roman, en in zip(roman_urdu, english, strict=True)
                )
            )
    headings = tuple(
        f"{chunk.heading}. {passage_context[chunk.heading]}"
        if passage_context and chunk.heading in passage_context
        else chunk.heading
        for chunk in candidates
    )
    score_sets = [
        scorer(
            question,
            tuple(
                f"{heading}: {wording}"
                for heading, wording in zip(headings, texts, strict=True)
            ),
        )
        for texts in wordings
    ]
    if any(
        len(scores) != len(candidates) or not all(isfinite(score) for score in scores)
        for scores in score_sets
    ):
        return None
    # Each chunk competes once, using its strongest approved wording.
    scores = tuple(max(variants) for variants in zip(*score_sets, strict=True))
    corroborated = _semantic_passage(query, candidates)
    combined = tuple(
        score + _CONCEPT_AGREEMENT_BONUS if chunk is corroborated else score
        for score, chunk in zip(scores, candidates, strict=True)
    )
    ranked = sorted(range(len(combined)), key=combined.__getitem__, reverse=True)
    best = ranked[0]
    minimum = (
        _DENSE_MIN_CORROBORATED_SIMILARITY
        if candidates[best] is corroborated
        else _DENSE_MIN_SIMILARITY
    )
    if scores[best] < minimum:
        return None
    if len(ranked) > 1 and combined[best] - combined[ranked[1]] < _DENSE_MIN_MARGIN:
        return None
    return candidates[best]


def _semantic_passage(
    query: frozenset[str], chunks: tuple[DocumentChunk, ...]
) -> DocumentChunk | None:
    if len(query) < 2:
        return None
    best: DocumentChunk | None = None
    best_score = 0.0
    for chunk in chunks:
        if not query <= chunk.embedding:
            continue
        # Cosine similarity of binary sparse vectors. Coverage is checked first
        # so a strong partial match cannot hide an unsupported qualifier.
        score = len(query) / sqrt(len(query) * len(chunk.embedding))
        if score < _MIN_SIMILARITY:
            continue
        if score > best_score:
            best, best_score = chunk, score
        elif score == best_score:
            best = None
    return best
