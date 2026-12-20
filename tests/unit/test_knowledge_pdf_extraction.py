"""Native PDF acceptance tests using deterministic in-memory synthetic fixtures."""

from __future__ import annotations

import multiprocessing
from ctypes import Array, c_int, c_ubyte
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from hashlib import sha256
from io import BytesIO
from time import sleep
from uuid import UUID

import pytest
from pypdf import PdfReader, PdfWriter, get_configuration

from medinexus.core.resource_config import ResourceLimits
from medinexus.knowledge import pdf_extraction
from medinexus.knowledge.documents import (
    ContentFingerprint,
    DocumentFormat,
    DocumentRecord,
    DocumentVersion,
)
from medinexus.knowledge.enums import (
    AuthorizationStatus,
    DataClassification,
    PermissionScope,
    SourceType,
)
from medinexus.knowledge.freshness import SourceFreshnessPolicy
from medinexus.knowledge.identity import TenantScope
from medinexus.knowledge.pdf_extraction import (
    AdministrativeField,
    ExtractedPage,
    PdfExtractionFailure,
    PdfExtractionResult,
    extract_native_pdf,
)
from medinexus.knowledge.permissions import SourceAuthorization
from medinexus.knowledge.sources import SourceRecord

NOW = datetime(2026, 1, 1, tzinfo=UTC)
SCOPE = TenantScope(tenant_id=UUID(int=21), facility_id=UUID(int=22))


def _stream(data: bytes, attributes: bytes = b"") -> bytes:
    return (
        b"<< /Length %d %s >>\nstream\n" % (len(data), attributes)
        + data
        + b"\nendstream"
    )


def _make_pdf(*streams: bytes, image: bool = False) -> bytes:
    """Build a minimal ASCII PDF with uncompressed content and a stable xref."""
    resources = b"<< /Font << /F1 3 0 R >>"
    if image:
        resources += b" /XObject << /Im %d 0 R >>" % (4 + 2 * len(streams))
    resources += b" >>"
    kids = b" ".join(b"%d 0 R" % (4 + 2 * i) for i in range(len(streams)))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [%s] /Count %d >>" % (kids, len(streams)),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for index, content in enumerate(streams):
        objects.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300]"
            b" /Resources %s /Contents %d 0 R >>" % (resources, 5 + 2 * index)
        )
        objects.append(_stream(content))
    if image:
        objects.append(
            _stream(
                b"\x00",
                b"/Type /XObject /Subtype /Image /Width 1 /Height 1"
                b" /ColorSpace /DeviceGray /BitsPerComponent 8",
            )
        )
    pdf = BytesIO()
    pdf.write(b"%PDF-1.4\n")
    offsets = []
    for number, obj in enumerate(objects, 1):
        offsets.append(pdf.tell())
        pdf.write(b"%d 0 obj\n%s\nendobj\n" % (number, obj))
    xref = pdf.tell()
    pdf.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1))
    for offset in offsets:
        pdf.write(b"%010d 00000 n \n" % offset)
    pdf.write(
        b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"
        % (len(objects) + 1, xref)
    )
    return pdf.getvalue()


def _fixture_pdf() -> bytes:
    return _make_pdf(
        b"BT /F1 12 Tf 24 250 Td (Clinic: General OPD) Tj 0 -16 Td (Day: Monday) Tj ET",
        b"BT /F1 12 Tf 24 250 Td (Hours: 09:00-11:00) Tj ET",
    )


def _fingerprint(data: bytes) -> ContentFingerprint:
    return ContentFingerprint(sha256=sha256(data).hexdigest(), size_bytes=len(data))


@dataclass(frozen=True)
class _Case:
    data: bytes
    source: SourceRecord
    authorization: SourceAuthorization
    document: DocumentRecord
    version: DocumentVersion
    scope: TenantScope = SCOPE
    limits: ResourceLimits = ResourceLimits()

    def with_data(self, data: bytes) -> _Case:
        return replace(
            self,
            data=data,
            version=self.version.model_copy(
                update={"content_fingerprint": _fingerprint(data)}
            ),
        )

    def extract(
        self, *, max_output_bytes: int = 65_536, deadline_seconds: float = 5.0
    ) -> PdfExtractionResult | PdfExtractionFailure:
        return extract_native_pdf(
            self.data,
            source=self.source,
            authorization=self.authorization,
            document=self.document,
            version=self.version,
            trusted_scope=self.scope,
            evaluation_time=NOW,
            limits=self.limits,
            max_output_bytes=max_output_bytes,
            deadline_seconds=deadline_seconds,
        )


@pytest.fixture
def case() -> _Case:
    data = _fixture_pdf()
    source = SourceRecord(
        source_id=UUID(int=23),
        scope=SCOPE,
        source_type=SourceType.SYNTHETIC,
        classification=DataClassification.SYNTHETIC,
        display_name="Synthetic OPD notice",
        review_owner_id=UUID(int=24),
        freshness_policy=SourceFreshnessPolicy(
            review_interval_seconds=60, max_content_age_seconds=60
        ),
    )
    authorization = SourceAuthorization(
        authorization_id=UUID(int=25),
        source_id=source.source_id,
        scope=SCOPE,
        status=AuthorizationStatus.APPROVED,
        permissions=frozenset({PermissionScope.EXTRACTION}),
        authority_reference="fixture-authority",
        evidence_reference="fixture-evidence",
        granted_at=NOW,
        reviewed_at=NOW,
    )
    document = DocumentRecord(
        document_id=UUID(int=26),
        source_id=source.source_id,
        scope=SCOPE,
        title="Synthetic OPD notice",
        document_format=DocumentFormat.PDF,
        classification=DataClassification.SYNTHETIC,
    )
    version = DocumentVersion(
        version_id=UUID(int=27),
        document_id=document.document_id,
        source_id=source.source_id,
        scope=SCOPE,
        version_number=1,
        classification=DataClassification.SYNTHETIC,
        content_fingerprint=_fingerprint(data),
        acquired_at=NOW,
    )
    return _Case(data, source, authorization, document, version)


def _parser_children() -> set[int | None]:
    return {
        child.pid
        for child in multiprocessing.active_children()
        if child.name == "medinexus-pdf-parser"
    }


def test_synthetic_notice_exact_output_and_repeatable_spawn(case: _Case) -> None:
    config = get_configuration()
    children = _parser_children()
    expected = PdfExtractionResult(
        UUID(int=23),
        UUID(int=26),
        UUID(int=27),
        SCOPE,
        _fingerprint(case.data),
        (
            ExtractedPage(1, "Clinic: General OPD\nDay: Monday"),
            ExtractedPage(2, "Hours: 09:00-11:00"),
        ),
        (
            AdministrativeField("clinic", "General OPD", 1),
            AdministrativeField("day", "Monday", 1),
            AdministrativeField("hours", "09:00-11:00", 2),
        ),
    )
    assert case.extract() == expected
    assert case.extract() == expected
    assert _parser_children() == children
    assert get_configuration() == config


def test_cross_tenant_and_exact_extraction_permission(case: _Case) -> None:
    other_tenant = TenantScope(tenant_id=UUID(int=29), facility_id=SCOPE.facility_id)
    assert replace(case, scope=other_tenant).extract() is (
        PdfExtractionFailure.RECORD_MISMATCH
    )
    denied = case.authorization.model_copy(
        update={"permissions": frozenset({PermissionScope.ACCESS})}
    )
    assert replace(case, authorization=denied).extract() is (
        PdfExtractionFailure.AUTHORIZATION_DENIED
    )


@pytest.mark.parametrize("field", ["source_id", "document_id", "scope"])
def test_document_version_linkage(case: _Case, field: str) -> None:
    value = TenantScope(tenant_id=UUID(int=29)) if field == "scope" else UUID(int=29)
    version = case.version.model_copy(update={field: value})
    assert (
        replace(case, version=version).extract() is PdfExtractionFailure.RECORD_MISMATCH
    )


@pytest.mark.parametrize("model", ["source", "document", "version"])
def test_only_synthetic_records_are_supported(case: _Case, model: str) -> None:
    record = getattr(case, model).model_copy(
        update={"classification": DataClassification.PUBLIC}
    )
    assert replace(case, **{model: record}).extract() is (
        PdfExtractionFailure.UNSUPPORTED_SOURCE
    )


def test_declared_format_must_be_pdf(case: _Case) -> None:
    document = case.document.model_copy(update={"document_format": DocumentFormat.TEXT})
    assert replace(case, document=document).extract() is (
        PdfExtractionFailure.UNSUPPORTED_SOURCE
    )


@pytest.mark.parametrize("change", [{"sha256": "ab" * 32}, {"size_bytes": 0}])
def test_fingerprint_includes_bytes_and_sha256(
    case: _Case, change: dict[str, object]
) -> None:
    fingerprint = case.version.content_fingerprint.model_copy(update=change)
    version = case.version.model_copy(update={"content_fingerprint": fingerprint})
    assert replace(case, version=version).extract() is (
        PdfExtractionFailure.FINGERPRINT_MISMATCH
    )


def test_oversize_rejected_before_worker(
    case: _Case, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unexpected_worker(*_args: object) -> None:
        pytest.fail("The worker must not start for oversized input.")

    monkeypatch.setattr(pdf_extraction, "_run_parser", unexpected_worker)
    data = case.data.ljust(1025, b" ")
    assert len(data) == 1025
    oversized = replace(
        case.with_data(data), limits=ResourceLimits(max_upload_bytes=1024)
    )
    assert oversized.extract() is PdfExtractionFailure.INPUT_LIMIT


def test_page_and_output_limits(case: _Case) -> None:
    assert replace(case, limits=ResourceLimits(max_pdf_pages=1)).extract() is (
        PdfExtractionFailure.PAGE_LIMIT
    )
    # The first page fits, but the complete document exceeds the output limit.
    assert case.extract(max_output_bytes=40) is PdfExtractionFailure.OUTPUT_LIMIT


@pytest.mark.parametrize("data", [b"not a PDF", b"%PDF-1.4\n%%EOF\n"])
def test_malformed_pdf(case: _Case, data: bytes) -> None:
    assert case.with_data(data).extract() is PdfExtractionFailure.MALFORMED_PDF


def test_encrypted_pdf_is_rejected_without_decryption(case: _Case) -> None:
    # Synthetic encrypted fixture only. The extraction service accepts no password.
    writer = PdfWriter(clone_from=PdfReader(BytesIO(case.data)))
    writer.encrypt("synthetic-fixture")
    with BytesIO() as stream:
        writer.write(stream)
        assert case.with_data(stream.getvalue()).extract() is (
            PdfExtractionFailure.ENCRYPTED_PDF
        )


def test_image_only_pdf_requires_ocr(case: _Case) -> None:
    image_only = _make_pdf(b"q 50 0 0 50 24 200 cm /Im Do Q", image=True)
    assert case.with_data(image_only).extract() is PdfExtractionFailure.OCR_REQUIRED


def _slow_worker(
    _input_buffer: Array[c_ubyte],
    _max_pages: int,
    _max_output_bytes: int,
    _buffer: Array[c_ubyte],
    length: c_int,
) -> None:
    length.value = 1
    sleep(30)


def test_worker_timeout_is_joined_and_does_not_hold_slot(
    case: _Case, monkeypatch: pytest.MonkeyPatch
) -> None:
    children = _parser_children()
    context = multiprocessing.get_context("spawn")
    started = context.RawValue(c_int, 0)
    with monkeypatch.context() as patch:
        patch.setattr(pdf_extraction, "_parser_worker", _slow_worker)
        patch.setattr(context, "RawValue", lambda *_args: started)
        assert case.extract() is PdfExtractionFailure.WORKER_TIMEOUT
    assert started.value == 1
    assert _parser_children() == children
    assert isinstance(case.extract(), PdfExtractionResult)


def test_worker_start_failure_releases_slot(
    case: _Case, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_start(_process: object) -> None:
        raise OSError("synthetic worker startup failure")

    children = _parser_children()
    with monkeypatch.context() as patch:
        patch.setattr(multiprocessing.get_context("spawn").Process, "start", fail_start)
        assert case.extract() is PdfExtractionFailure.WORKER_FAILED
    assert _parser_children() == children
    assert isinstance(case.extract(), PdfExtractionResult)
