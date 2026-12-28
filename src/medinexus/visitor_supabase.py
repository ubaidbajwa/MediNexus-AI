"""Server-only reader for the synthetic Supabase visitor catalog."""

import re
from http.client import HTTPException as TransportError
from http.client import HTTPSConnection
from json import dumps
from os import getenv
from typing import Literal

from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from medinexus.knowledge.document_answers import (
    DocumentChunk,
    PassageScorer,
    _terms,
    retrieve_passage,
)
from medinexus.knowledge.grounded_generation import AnswerLanguage, approved_wording
from medinexus.knowledge.pilot_vectors import normalize_pilot_question, query_vector

Tenant = Literal["cedar", "maple", "birch"]
_MAX_RESPONSE = 16_384
_PASSAGE_CONTEXT = {
    "Help desk location": (
        "Visitor information and wayfinding assistance inside the hospital"
    ),
}
_SEMANTIC_TOPIC_TERMS = frozenset(
    {
        "shuttle",
        "cloakroom",
        "pharmacy",
        "medicine",
        "medication",
        "dawai",
        "dose",
        "wheelchair",
    }
)


def _semantic_candidates(
    question: str, chunks: tuple[DocumentChunk, ...]
) -> tuple[DocumentChunk, ...]:
    """Preserve explicit topics when comparing semantically similar passages."""
    terms = _terms(question)
    required = terms & _SEMANTIC_TOPIC_TERMS
    if "madad" in terms and terms & {"rasta", "raasta"}:
        required |= {"help"}
    return tuple(chunk for chunk in chunks if required <= _terms(chunk.heading))


class _Row(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    heading: str = Field(min_length=1, max_length=80)
    body: str = Field(min_length=1, max_length=500)
    page_number: int | None = Field(ge=1)


_ROWS = TypeAdapter(list[_Row])


class VisitorCatalogUnavailable(RuntimeError):
    """The staging catalog could not fulfill a bounded server request."""


class SupabaseVisitorCatalog:
    def __init__(
        self, origin: str, secret: str, *, scorer: PassageScorer | None = None
    ) -> None:
        match = re.fullmatch(r"https://([a-z0-9]+\.supabase\.co)", origin)
        if not match or not re.fullmatch(r"sb_secret_[A-Za-z0-9_-]+", secret):
            raise ValueError("Invalid staging Supabase configuration.")
        self._host = match[1]
        self._secret = secret
        self._scorer = scorer

    @classmethod
    def from_environment(
        cls, *, scorer: PassageScorer | None = None
    ) -> "SupabaseVisitorCatalog | None":
        origin = getenv("MEDINEXUS_SUPABASE_URL")
        secret = getenv("MEDINEXUS_SUPABASE_SECRET_KEY")
        if origin is None and secret is None:
            return None
        return cls(origin or "", secret or "", scorer=scorer)

    def _search(self, tenant: Tenant, vector: list[int]) -> list[_Row]:
        connection = HTTPSConnection(self._host, timeout=4)
        try:
            connection.request(
                "POST",
                "/rest/v1/rpc/medinexus_pilot_search",
                body=dumps({"pilot_tenant": tenant, "query_vector": str(vector)}),
                headers={"apikey": self._secret, "Content-Type": "application/json"},
            )
            response = connection.getresponse()
            payload = response.read(_MAX_RESPONSE + 1)
            if response.status != 200 or len(payload) > _MAX_RESPONSE:
                raise VisitorCatalogUnavailable("Visitor catalog request failed.")
            return _ROWS.validate_json(payload, strict=True)
        except (OSError, TransportError, ValidationError):
            raise VisitorCatalogUnavailable("Visitor catalog request failed.") from None
        finally:
            connection.close()

    def answer(
        self, tenant: Tenant, question: str, language: AnswerLanguage
    ) -> dict[str, str | None]:
        fallback = {
            "answer": (
                "Available hospital documents se is jawab ki tasdeeq nahi ho saki."
                if language == "ur-Latn"
                else "I couldn't verify that from the available hospital documents."
            ),
            "citation": None,
        }
        question = normalize_pilot_question(question)
        vector = query_vector(question)
        if not any(vector):
            return fallback
        rows = self._search(tenant, vector)
        chunks = tuple(DocumentChunk(r.heading, r.body, r.page_number) for r in rows)
        passage = retrieve_passage(question, chunks, language=language)
        if passage is None and self._scorer is not None:
            candidates = _semantic_candidates(question, chunks)
            passage = retrieve_passage(
                question,
                candidates,
                scorer=self._scorer,
                language=language,
            )
            if (
                passage is None
                and language == "en"
                and any(chunk.heading in _PASSAGE_CONTEXT for chunk in candidates)
            ):
                passage = retrieve_passage(
                    question,
                    candidates,
                    scorer=self._scorer,
                    language=language,
                    passage_context=_PASSAGE_CONTEXT,
                )
        if passage is None:
            return fallback
        answer = approved_wording(passage.text, language)
        if not answer:
            return fallback
        row = rows[chunks.index(passage)]
        citation = f"{row.title} · {row.heading}"
        if row.page_number is not None:
            citation += f" · Page {row.page_number}"
        return {"answer": answer, "citation": citation}
