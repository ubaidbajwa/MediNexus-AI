"""Local cited answers from reviewed synthetic visitor FAQ records."""

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from medinexus.core.resource_config import ResourceLimits
from medinexus.knowledge.authorization import evaluate_source_authorization
from medinexus.knowledge.documents import (
    ContentFingerprint,
    DocumentFormat,
    DocumentRecord,
    DocumentVersion,
)
from medinexus.knowledge.enums import PermissionScope
from medinexus.knowledge.identity import TenantScope
from medinexus.knowledge.pdf_extraction import (
    PdfExtractionFailure,
    _validate_extraction_input,
)
from medinexus.knowledge.permissions import SourceAuthorization
from medinexus.knowledge.sources import SourceRecord

_QUESTIONS = frozenset(
    {"what are the visiting hours", "visiting hours", "visiting hours kya hain"}
)
_TIME = r"(?:[01][0-9]|2[0-3]):[0-5][0-9]"
_FAQ = re.compile(rf"Visiting hours: ({_TIME}-{_TIME}) and ({_TIME}-{_TIME})")


@dataclass(frozen=True, slots=True)
class VisitorHoursAnswer:
    windows: tuple[str, str]
    citation_title: str
    citation_section: str
    source_id: UUID
    document_id: UUID
    version_id: UUID
    content_fingerprint: ContentFingerprint


def is_visiting_hours_question(question: str) -> bool:
    return (
        type(question) is str
        and len(question) <= 120
        and " ".join(question.casefold().split()).removesuffix("?") in _QUESTIONS
    )


def parse_visiting_hours(text: str) -> tuple[str, str] | None:
    match = _FAQ.fullmatch(text.strip())
    return (match[1], match[2]) if match else None


def answer_visitor_hours(
    question: str,
    data: bytes,
    *,
    source: SourceRecord,
    authorization: SourceAuthorization | None,
    document: DocumentRecord,
    version: DocumentVersion,
    trusted_scope: TenantScope,
    evaluation_time: datetime,
    limits: ResourceLimits,
) -> VisitorHoursAnswer | None:
    """Return a cited fixture answer or no evidence, using trusted service inputs."""
    if not is_visiting_hours_question(question):
        return None

    verified = _validate_extraction_input(
        data,
        source=source,
        authorization=authorization,
        document=document,
        version=version,
        trusted_scope=trusted_scope,
        evaluation_time=evaluation_time,
        limits=limits,
        document_format=DocumentFormat.TEXT,
    )
    if isinstance(verified, PdfExtractionFailure):
        return None
    display = evaluate_source_authorization(
        source, authorization, trusted_scope, PermissionScope.DISPLAY, evaluation_time
    )
    policy = source.freshness_policy
    if (
        not display.allowed
        or policy is None
        or not (
            timedelta()
            <= evaluation_time - verified.acquired_at
            < timedelta(seconds=policy.max_content_age_seconds)
        )
    ):
        return None

    try:
        windows = parse_visiting_hours(data.decode("utf-8"))
    except UnicodeDecodeError:
        return None
    if windows is None:
        return None
    return VisitorHoursAnswer(
        windows,
        document.title,
        "Visiting hours",
        verified.source_id,
        verified.document_id,
        verified.version_id,
        verified.content_fingerprint,
    )
