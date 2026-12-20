"""Local native text extraction for trusted synthetic administrative PDFs."""

from __future__ import annotations

import json
import multiprocessing
from ctypes import Array, c_int, c_ubyte
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from hashlib import sha256
from io import BytesIO
from threading import Lock
from time import monotonic
from uuid import UUID

from pypdf import PdfReader, apply_configuration
from pypdf.errors import LimitReachedError, PyPdfError

from medinexus.core.resource_config import ResourceLimits
from medinexus.knowledge.authorization import evaluate_source_authorization
from medinexus.knowledge.documents import (
    ContentFingerprint,
    DocumentFormat,
    DocumentRecord,
    DocumentVersion,
)
from medinexus.knowledge.enums import DataClassification, PermissionScope
from medinexus.knowledge.identity import TenantScope
from medinexus.knowledge.permissions import SourceAuthorization
from medinexus.knowledge.sources import SourceRecord

_DEFAULT_LIMITS = ResourceLimits()
_MAX_OUTPUT_BYTES = 64 * 1024
_MAX_SECONDS = 5.0
_STREAM_BYTES = 1024 * 1024
_WORKER_SLOT = Lock()
_FIELD_NAMES = frozenset({"clinic", "day", "hours"})


class PdfExtractionFailure(StrEnum):
    """Stable rejection codes with no document contents or parser diagnostics."""

    INVALID_INPUT = "invalid_input"
    UNSUPPORTED_SOURCE = "unsupported_source"
    RECORD_MISMATCH = "record_mismatch"
    AUTHORIZATION_DENIED = "authorization_denied"
    FINGERPRINT_MISMATCH = "fingerprint_mismatch"
    INPUT_LIMIT = "input_limit"
    PAGE_LIMIT = "page_limit"
    OUTPUT_LIMIT = "output_limit"
    PARSER_LIMIT = "parser_limit"
    MALFORMED_PDF = "malformed_pdf"
    ENCRYPTED_PDF = "encrypted_pdf"
    OCR_REQUIRED = "ocr_required"
    NO_TEXT = "no_text"
    WORKER_BUSY = "worker_busy"
    WORKER_TIMEOUT = "worker_timeout"
    WORKER_FAILED = "worker_failed"


@dataclass(frozen=True, slots=True)
class ExtractedPage:
    page_number: int
    text: str


@dataclass(frozen=True, slots=True)
class AdministrativeField:
    name: str
    value: str
    page_number: int


@dataclass(frozen=True, slots=True)
class PdfExtractionResult:
    source_id: UUID
    document_id: UUID
    version_id: UUID
    scope: TenantScope
    content_fingerprint: ContentFingerprint
    pages: tuple[ExtractedPage, ...]
    fields: tuple[AdministrativeField, ...]


def _scope_fields(scope: object) -> dict[str, object]:
    if type(scope) is not TenantScope:
        raise ValueError("Expected a tenant scope.")
    return dict(vars(scope))


def _validated_version(version: DocumentVersion) -> DocumentVersion:
    fields: dict[str, object] = dict(vars(version))
    fields["scope"] = _scope_fields(fields.get("scope"))
    for name in ("content_fingerprint", "normalized_fingerprint"):
        value = fields.get(name)
        if name == "normalized_fingerprint" and value is None:
            continue
        if type(value) is not ContentFingerprint:
            raise ValueError("Expected a content fingerprint.")
        fields[name] = vars(value)
    return DocumentVersion.model_validate(fields, strict=True)


def _parse_pages(
    data: bytes, max_pages: int, max_output_bytes: int
) -> list[str] | PdfExtractionFailure:
    failure = PdfExtractionFailure
    try:
        with (
            apply_configuration(
                maximum_declared_stream_length=_STREAM_BYTES,
                array_based_stream_maximum_output_length=_STREAM_BYTES,
                zlib_maximum_output_length=_STREAM_BYTES,
                lzw_maximum_output_length=_STREAM_BYTES,
                run_length_maximum_output_length=_STREAM_BYTES,
                ascii85_maximum_output_length=_STREAM_BYTES,
                image_maximum_buffer_size=_STREAM_BYTES,
                stream_decoding_work_maximum_length=4 * _STREAM_BYTES,
                stream_parsing_work_maximum_count=50_000,
                page_tree_maximum_entries=1_000,
                page_tree_maximum_depth=20,
                xform_maximum_invocations_per_extraction=100,
            ),
            BytesIO(data) as stream,
            PdfReader(
                stream,
                strict=True,
                xref_stream_maximum_entries=4_096,
                xref_rebuild_maximum_entries=4_096,
            ) as reader,
        ):
            if reader.is_encrypted:
                return failure.ENCRYPTED_PDF
            if len(reader.pages) > max_pages:
                return failure.PAGE_LIMIT
            pages = []
            size = 0
            for page in reader.pages:
                text = "\n".join(
                    line
                    for raw in page.extract_text().splitlines()
                    if (line := raw.strip())
                )
                if not text and page.images.keys():
                    return failure.OCR_REQUIRED
                size += len(text.encode("utf-8"))
                if size > max_output_bytes:
                    return failure.OUTPUT_LIMIT
                pages.append(text)
            return pages if any(pages) else failure.NO_TEXT
    except LimitReachedError:
        return failure.PARSER_LIMIT
    except (PyPdfError, ValueError, RecursionError):
        return failure.MALFORMED_PDF


def _parser_worker(
    input_buffer: Array[c_ubyte],
    max_pages: int,
    max_output_bytes: int,
    buffer: Array[c_ubyte],
    length: c_int,
) -> None:
    parsed = _parse_pages(bytes(input_buffer), max_pages, max_output_bytes)
    payload = json.dumps(parsed, ensure_ascii=False).encode("utf-8")
    if len(payload) > len(buffer):
        return
    memoryview(buffer).cast("B")[: len(payload)] = payload
    length.value = len(payload)


def _run_parser(
    data: bytes, max_pages: int, max_output_bytes: int, deadline_seconds: float
) -> tuple[str, ...] | PdfExtractionFailure:
    if not _WORKER_SLOT.acquire(blocking=False):
        return PdfExtractionFailure.WORKER_BUSY
    try:
        return _spawn_parser(data, max_pages, max_output_bytes, deadline_seconds)
    finally:
        _WORKER_SLOT.release()


def _spawn_parser(
    data: bytes, max_pages: int, max_output_bytes: int, deadline_seconds: float
) -> tuple[str, ...] | PdfExtractionFailure:
    # Fixed shared memory lets the child finish without a blocking IPC write.
    deadline = monotonic() + deadline_seconds
    context = multiprocessing.get_context("spawn")
    try:
        input_buffer = context.RawArray(c_ubyte, len(data))
        memoryview(input_buffer).cast("B")[:] = data
        buffer = context.RawArray(c_ubyte, 6 * max_output_bytes + 4 * max_pages + 128)
        length = context.RawValue(c_int, 0)
        process = context.Process(
            target=_parser_worker,
            args=(input_buffer, max_pages, max_output_bytes, buffer, length),
            name="medinexus-pdf-parser",
        )
    except OSError:
        return PdfExtractionFailure.WORKER_FAILED
    try:
        process.start()
        process.join(max(0.0, deadline - monotonic()))
        if process.is_alive() or monotonic() >= deadline:
            return PdfExtractionFailure.WORKER_TIMEOUT
        if process.exitcode != 0 or not 0 < length.value <= len(buffer):
            return PdfExtractionFailure.WORKER_FAILED
        payload = json.loads(memoryview(buffer).cast("B")[: length.value].tobytes())
        if isinstance(payload, str):
            return PdfExtractionFailure(payload)
        if isinstance(payload, list) and all(isinstance(page, str) for page in payload):
            return tuple(payload)
        return PdfExtractionFailure.WORKER_FAILED
    except (OSError, RuntimeError, ValueError):
        return PdfExtractionFailure.WORKER_FAILED
    finally:
        if process.pid is not None and process.is_alive():
            process.terminate()
            process.join(1.0)
            if process.is_alive():
                process.kill()
                process.join()
        process.close()


def _validate_extraction_input(
    data: bytes,
    *,
    source: SourceRecord,
    authorization: SourceAuthorization | None,
    document: DocumentRecord,
    version: DocumentVersion,
    trusted_scope: TenantScope,
    evaluation_time: datetime,
    limits: ResourceLimits,
    document_format: DocumentFormat,
) -> DocumentVersion | PdfExtractionFailure:
    """Apply the shared synthetic input and authorization gates before decoding."""
    failure = PdfExtractionFailure
    if (
        type(data) is not bytes
        or type(source) is not SourceRecord
        or type(document) is not DocumentRecord
        or type(version) is not DocumentVersion
        or type(limits) is not ResourceLimits
    ):
        return failure.INVALID_INPUT
    try:
        limits = ResourceLimits.model_validate(vars(limits), strict=True)
        scope = TenantScope.model_validate(_scope_fields(trusted_scope), strict=True)
        document = DocumentRecord.model_validate(
            {**vars(document), "scope": _scope_fields(document.scope)}, strict=True
        )
        version = _validated_version(version)
    except (AttributeError, ValueError):
        return failure.INVALID_INPUT

    if len(data) > min(limits.max_upload_bytes, _DEFAULT_LIMITS.max_upload_bytes):
        return failure.INPUT_LIMIT
    if (
        getattr(source, "classification", None) is not DataClassification.SYNTHETIC
        or document.classification is not DataClassification.SYNTHETIC
        or version.classification is not DataClassification.SYNTHETIC
        or document.document_format is not document_format
    ):
        return failure.UNSUPPORTED_SOURCE
    if (
        getattr(source, "source_id", None) != document.source_id
        or document.source_id != version.source_id
        or document.document_id != version.document_id
        or document.scope != scope
        or version.scope != scope
    ):
        return failure.RECORD_MISMATCH
    decision = evaluate_source_authorization(
        source, authorization, scope, PermissionScope.EXTRACTION, evaluation_time
    )
    if not decision.allowed:
        return failure.AUTHORIZATION_DENIED
    fingerprint = version.content_fingerprint
    if (
        len(data) != fingerprint.size_bytes
        or sha256(data).hexdigest() != fingerprint.sha256
    ):
        return failure.FINGERPRINT_MISMATCH
    return version


def extract_native_pdf(
    data: bytes,
    *,
    source: SourceRecord,
    authorization: SourceAuthorization | None,
    document: DocumentRecord,
    version: DocumentVersion,
    trusted_scope: TenantScope,
    evaluation_time: datetime,
    limits: ResourceLimits,
    max_output_bytes: int = _MAX_OUTPUT_BYTES,
    deadline_seconds: float = _MAX_SECONDS,
) -> PdfExtractionResult | PdfExtractionFailure:
    """Extract a trusted synthetic fixture under supplied authority and limits.

    Callers supply authoritative records, trusted synthetic bytes, scope, and
    time. This service does not admit arbitrary uploads or establish trust.
    """
    failure = PdfExtractionFailure
    if (
        type(max_output_bytes) is not int
        or not 0 < max_output_bytes <= _MAX_OUTPUT_BYTES
        or type(deadline_seconds) not in (float, int)
        or not 0 < deadline_seconds <= _MAX_SECONDS
    ):
        return failure.INVALID_INPUT
    verified = _validate_extraction_input(
        data,
        source=source,
        authorization=authorization,
        document=document,
        version=version,
        trusted_scope=trusted_scope,
        evaluation_time=evaluation_time,
        limits=limits,
        document_format=DocumentFormat.PDF,
    )
    if isinstance(verified, PdfExtractionFailure):
        return verified
    if not data.startswith(b"%PDF-"):
        return failure.MALFORMED_PDF
    parsed = _run_parser(
        data,
        min(limits.max_pdf_pages, _DEFAULT_LIMITS.max_pdf_pages),
        max_output_bytes,
        min(deadline_seconds, limits.request_timeout_seconds),
    )
    if isinstance(parsed, PdfExtractionFailure):
        return parsed
    pages = tuple(ExtractedPage(number, text) for number, text in enumerate(parsed, 1))
    fields = []
    for page in pages:
        for line in page.text.splitlines():
            label, separator, raw_value = line.partition(":")
            name = label.strip().lower()
            value = raw_value.strip()
            if separator and name in _FIELD_NAMES and value:
                fields.append(AdministrativeField(name, value, page.page_number))
    return PdfExtractionResult(
        verified.source_id,
        verified.document_id,
        verified.version_id,
        verified.scope,
        verified.content_fingerprint,
        pages,
        tuple(fields),
    )
