from __future__ import annotations

from datetime import UTC, datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from uuid import UUID

import pytest

from medinexus.core.resource_config import ResourceLimits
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
from medinexus.knowledge.permissions import SourceAuthorization
from medinexus.knowledge.scanned_pdf_ocr import (
    PdfRasterizerRuntime,
    ScannedPdfOcrFailure,
    ScannedPdfOcrResult,
    extract_scanned_pdf_ocr,
)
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


@pytest.fixture
def case() -> tuple[
    bytes, SourceRecord, SourceAuthorization, DocumentRecord, DocumentVersion
]:
    data = _make_pdf(b"\x00", image=True)
    source = SourceRecord(
        source_id=UUID(int=23),
        scope=SCOPE,
        source_type=SourceType.SYNTHETIC,
        classification=DataClassification.SYNTHETIC,
        display_name="Synthetic scanned notice",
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
        title="Synthetic scanned notice",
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
        content_fingerprint=ContentFingerprint(
            sha256=sha256(data).hexdigest(), size_bytes=len(data)
        ),
        acquired_at=NOW,
    )
    return data, source, authorization, document, version


def test_scanned_pdf_reuses_ocr_and_preserves_page_provenance(
    case: tuple[
        bytes, SourceRecord, SourceAuthorization, DocumentRecord, DocumentVersion
    ],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    data, source, authorization, document, version = case
    module = __import__("medinexus.knowledge.scanned_pdf_ocr", fromlist=["module"])
    rasterize_kwargs: dict[str, object] = {}
    monkeypatch.setattr(module, "_runtime_path", lambda runtime: Path("pdftoppm.exe"))
    monkeypatch.setattr(
        module,
        "_runtime_paths",
        lambda runtime: (Path("tesseract.exe"), Path("tessdata")),
    )
    monkeypatch.setattr(
        module,
        "_rasterize",
        lambda *args, **kwargs: (
            rasterize_kwargs.update(kwargs) or (b"png-one", b"png-two")
        ),
    )
    monkeypatch.setattr(module, "_prepare_png", lambda data, max_pixels: b"prepared")
    monkeypatch.setattr(
        module,
        "_recognize",
        lambda runtime, png, deadline, max_output_bytes: (
            b"clinic: General OPD\nhours: 09:00-11:00"
        ),
    )

    result = extract_scanned_pdf_ocr(
        data,
        source=source,
        authorization=authorization,
        document=document,
        version=version,
        trusted_scope=SCOPE,
        evaluation_time=NOW,
        limits=ResourceLimits(),
        rasterizer=PdfRasterizerRuntime(Path("pdftoppm.exe"), "hash"),
        ocr_runtime=object(),  # type: ignore[arg-type]
        max_output_bytes=65_536,
        deadline_seconds=30.0,
    )

    assert isinstance(result, ScannedPdfOcrResult)
    assert [page.page_number for page in result.pages] == [1, 2]
    assert all(field.page_number in {1, 2} for field in result.fields)
    assert result.content_fingerprint == version.content_fingerprint
    assert rasterize_kwargs["max_output_bytes"] == module._MAX_RASTER_OUTPUT_BYTES


def test_native_text_pdf_is_not_silently_sent_to_ocr(
    case: tuple[
        bytes, SourceRecord, SourceAuthorization, DocumentRecord, DocumentVersion
    ],
) -> None:
    _, source, authorization, document, version = case
    data = _make_pdf(
        b"BT /F1 12 Tf 24 250 Td (Clinic: General OPD) Tj ET",
    )
    version = version.model_copy(
        update={
            "content_fingerprint": ContentFingerprint(
                sha256=sha256(data).hexdigest(), size_bytes=len(data)
            )
        }
    )

    result = extract_scanned_pdf_ocr(
        data,
        source=source,
        authorization=authorization,
        document=document,
        version=version,
        trusted_scope=SCOPE,
        evaluation_time=NOW,
        limits=ResourceLimits(),
        rasterizer=PdfRasterizerRuntime(Path("missing.exe"), "bad"),
        ocr_runtime=object(),  # type: ignore[arg-type]
        max_output_bytes=65_536,
        deadline_seconds=30.0,
    )

    assert result is ScannedPdfOcrFailure.NATIVE_TEXT_PRESENT
