from __future__ import annotations

import subprocess
from datetime import UTC, datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from subprocess import DEVNULL
from uuid import UUID

import pytest
from PIL import Image

from medinexus.core.resource_config import ResourceLimits
from medinexus.knowledge import scanned_pdf_ocr as scanned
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
from medinexus.knowledge.ocr_extraction import _OCR_SLOT, OcrFailure, TesseractRuntime
from medinexus.knowledge.pdf_extraction import PdfExtractionFailure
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
RUNTIME = TesseractRuntime(Path("tesseract.exe"), Path("tessdata"), "hash", "hash")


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


@pytest.mark.parametrize(
    ("name", "value", "expected"),
    [
        ("hours", "08:00-12:00", "08:00-12:00"),
        ("hours", "08:00- 12:00", "08:00-12:00"),
        ("hours", "08:00 -12:00", "08:00-12:00"),
        ("hours", "08:00 \t-\t 12:00", "08:00-12:00"),
        ("hours", "23:30 - 00:15", "23:30-00:15"),
        ("hours", "24:00 - 12:00", "24:00 - 12:00"),
        ("hours", "08:60 - 12:00", "08:60 - 12:00"),
        ("hours", "08:00 - 12:60", "08:00 - 12:60"),
        ("hours", "8:00 - 12:00", "8:00 - 12:00"),
        ("hours", "08:00 – 12:00", "08:00 – 12:00"),
        ("hours", "Mon 08:00 - 12:00", "Mon 08:00 - 12:00"),
        ("desk", "08:00 - 12:00", "08:00 - 12:00"),
    ],
)
def test_canonical_field_value(name: str, value: str, expected: str) -> None:
    assert scanned._canonical_field_value(name, value) == expected


def test_urdu_fields_use_localized_labels_and_keep_page_anchors() -> None:
    lines = (
        "کلینک: عمومی",
        "دن: پیر",
        "ڈیسک: استقبال",
        "اوقات: 08:00 - 12:00",
        "نامعلوم: کوئی قدر",
        "دن:",
        "Desk: Reception",
    )
    assert [
        (field.name, field.value, field.page_number)
        for field in scanned._page_fields(lines, 3, urdu=True)
    ] == [
        ("clinic", "عمومی", 3),
        ("day", "پیر", 3),
        ("desk", "استقبال", 3),
        ("hours", "08:00-12:00", 3),
    ]


@pytest.mark.parametrize(
    ("responses", "budget", "expected"),
    [
        ((b"Desk: Reception",), 100, "Desk: Reception"),
        ((b"noise", b"Desk: Reception", b""), 100, "Desk: Reception"),
        (
            (b"noise", b"Desk: Reception", b"Desk: Records"),
            100,
            ScannedPdfOcrFailure.OCR_FAILED,
        ),
        ((b"noise", b"", b""), 100, "noise"),
        ((b"noise", b"Desk: Reception"), 20, ScannedPdfOcrFailure.OCR_OUTPUT_LIMIT),
    ],
)
def test_page_orientation_recovery(
    monkeypatch: pytest.MonkeyPatch,
    responses: tuple[bytes, ...],
    budget: int,
    expected: str | ScannedPdfOcrFailure,
) -> None:
    responses_iter = iter(responses)
    attempts: list[tuple[bytes, float, int]] = []

    def recognize(
        runtime: TesseractRuntime, png: bytes, deadline: float, remaining: int
    ) -> bytes:
        attempts.append((png, deadline, remaining))
        return next(responses_iter)

    monkeypatch.setattr(scanned, "_recognize", recognize)
    monkeypatch.setattr(
        scanned, "_rotate_prepared_png", lambda png, turn: bytes([turn])
    )
    monkeypatch.setattr(scanned, "monotonic", lambda: 0.0)
    result = scanned._recognize_page(RUNTIME, b"upright", 2, 10.0, budget)
    assert [attempt[0] for attempt in attempts] == [
        b"upright",
        bytes([Image.Transpose.ROTATE_90]),
        bytes([Image.Transpose.ROTATE_270]),
    ][: len(responses)]
    assert [attempt[1] for attempt in attempts] == [10.0] * len(responses)
    assert [attempt[2] for attempt in attempts] == [
        budget - sum(map(len, responses[:index])) for index in range(len(responses))
    ]
    if isinstance(expected, ScannedPdfOcrFailure):
        assert result is expected
    else:
        assert isinstance(result, tuple)
        page, fields, remaining = result
        assert (page.text, page.page_number) == (expected, 2)
        assert [field.page_number for field in fields] == (
            [2] if ":" in expected else []
        )
        assert remaining == budget - sum(map(len, responses))


@pytest.mark.parametrize("output_limit", [100, 42])
def test_scanned_pdf_reuses_ocr_and_preserves_page_provenance(
    case: tuple[
        bytes, SourceRecord, SourceAuthorization, DocumentRecord, DocumentVersion
    ],
    monkeypatch: pytest.MonkeyPatch,
    output_limit: int,
) -> None:
    data, source, authorization, document, version = case
    with Image.new("L", (2, 2), 255) as image, BytesIO() as output:
        image.putpixel((0, 0), 0)
        image.save(output, format="PNG")
        png = output.getvalue()
    recognized = b"clinic: General OPD\nhours: 09:00- 11:00"
    budgets: list[int] = []

    def recognize(
        runtime: TesseractRuntime, prepared: bytes, deadline: float, budget: int
    ) -> bytes | OcrFailure:
        assert runtime is RUNTIME
        with Image.open(BytesIO(prepared)) as image:
            assert image.mode == "L"
            assert image.getextrema() == (0, 255)
        budgets.append(budget)
        return recognized if len(recognized) <= budget else OcrFailure.OUTPUT_LIMIT

    rasterize_kwargs: dict[str, object] = {}
    monkeypatch.setattr(scanned, "_runtime_path", lambda runtime: Path("pdftoppm.exe"))
    monkeypatch.setattr(
        scanned,
        "_runtime_paths",
        lambda runtime: (Path("tesseract.exe"), Path("tessdata")),
    )
    monkeypatch.setattr(
        scanned,
        "_rasterize",
        lambda *args, **kwargs: rasterize_kwargs.update(kwargs) or (png, png),
    )
    monkeypatch.setattr(scanned, "_recognize", recognize)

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
        ocr_runtime=RUNTIME,
        max_output_bytes=output_limit,
        deadline_seconds=30.0,
    )

    assert budgets == [output_limit, output_limit - len(recognized)]
    assert rasterize_kwargs["max_output_bytes"] == scanned._MAX_RASTER_OUTPUT_BYTES
    if output_limit == 42:
        assert result is ScannedPdfOcrFailure.OCR_OUTPUT_LIMIT
    else:
        assert isinstance(result, ScannedPdfOcrResult)
        assert [page.page_number for page in result.pages] == [1, 2]
        assert [field.page_number for field in result.fields] == [1, 1, 2, 2]
        assert result.pages[0].text == recognized.decode("utf-8")
        assert result.fields[1].value == "09:00-11:00"
        assert result.content_fingerprint == version.content_fingerprint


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
        ocr_runtime=RUNTIME,
        max_output_bytes=65_536,
        deadline_seconds=30.0,
    )

    assert result is ScannedPdfOcrFailure.NATIVE_TEXT_PRESENT


@pytest.mark.parametrize("native_end", [12.0, 15.0])
def test_scanned_pdf_shares_request_deadline(
    case: tuple[
        bytes, SourceRecord, SourceAuthorization, DocumentRecord, DocumentVersion
    ],
    monkeypatch: pytest.MonkeyPatch,
    native_end: float,
) -> None:
    data, source, authorization, document, version = case
    now = 10.0

    def native(*args: object, **kwargs: object) -> PdfExtractionFailure:
        nonlocal now
        assert kwargs["deadline_seconds"] == 5.0
        now = native_end
        return PdfExtractionFailure.OCR_REQUIRED

    raster_deadlines = []

    def rasterize(*args: object, **kwargs: object) -> ScannedPdfOcrFailure:
        assert _OCR_SLOT.locked()
        raster_deadlines.append(kwargs["deadline"])
        return ScannedPdfOcrFailure.RASTERIZER_FAILED

    monkeypatch.setattr(scanned, "monotonic", lambda: now)
    monkeypatch.setattr(scanned, "extract_native_pdf", native)
    monkeypatch.setattr(scanned, "_runtime_path", lambda runtime: Path("pdftoppm.exe"))
    monkeypatch.setattr(scanned, "_runtime_paths", lambda runtime: (Path(), Path()))
    monkeypatch.setattr(scanned, "_rasterize", rasterize)
    result = extract_scanned_pdf_ocr(
        data,
        source=source,
        authorization=authorization,
        document=document,
        version=version,
        trusted_scope=SCOPE,
        evaluation_time=NOW,
        limits=ResourceLimits(request_timeout_seconds=5),
        rasterizer=PdfRasterizerRuntime(Path("pdftoppm.exe"), "hash"),
        ocr_runtime=RUNTIME,
    )

    assert not _OCR_SLOT.locked()
    if native_end == 15.0:
        assert result is ScannedPdfOcrFailure.WORKER_TIMEOUT
        assert raster_deadlines == []
    else:
        assert result is ScannedPdfOcrFailure.RASTERIZER_FAILED
        assert raster_deadlines == [15.0]


@pytest.mark.parametrize(
    ("outputs", "running", "expected"),
    [
        ({"page-02.png": b"b", "page-01.png": b"a"}, False, (b"a", b"b")),
        (
            {"page-1.png": b"a", "page-01.png": b"b"},
            False,
            ScannedPdfOcrFailure.RASTERIZER_FAILED,
        ),
        ({"page-2.png": b"a"}, False, ScannedPdfOcrFailure.RASTERIZER_FAILED),
        ({"page-x.png": b"a"}, False, ScannedPdfOcrFailure.RASTERIZER_FAILED),
        ({"page-1.png": b""}, False, ScannedPdfOcrFailure.RASTERIZER_FAILED),
        ({"page-1.png": b"abc"}, True, ScannedPdfOcrFailure.RASTERIZER_OUTPUT_LIMIT),
        ({"page-1.png": b"abc"}, False, ScannedPdfOcrFailure.RASTERIZER_OUTPUT_LIMIT),
        ({}, True, ScannedPdfOcrFailure.RASTERIZER_TIMEOUT),
    ],
)
def test_rasterizer_output_and_cleanup(
    monkeypatch: pytest.MonkeyPatch,
    outputs: dict[str, bytes],
    running: bool,
    expected: tuple[bytes, ...] | ScannedPdfOcrFailure,
) -> None:
    now = 0.0
    lifecycle: list[str] = []

    class Child:
        def poll(self) -> int | None:
            return None if running else 0

        def kill(self) -> None:
            lifecycle.append("kill")

        def wait(self, *, timeout: float) -> int:
            assert 0 < timeout <= 1.0
            lifecycle.append("wait")
            return -1

    def launch(command: tuple[str, ...], **kwargs: object) -> Child:
        assert command[1:8] == ("-png", "-scale-to", "1000", "-f", "1", "-l", "3")
        assert kwargs["shell"] is False
        assert kwargs["stderr"] == DEVNULL
        root = Path(command[-1]).parent
        for name, content in outputs.items():
            (root / name).write_bytes(content)
        return Child()

    def advance(seconds: float) -> None:
        nonlocal now
        assert seconds == 0.01
        now += seconds

    monkeypatch.setattr(subprocess, "Popen", launch)
    monkeypatch.setattr(scanned, "monotonic", lambda: now)
    monkeypatch.setattr(scanned, "sleep", advance)
    result = scanned._rasterize(
        b"synthetic input",
        Path("pdftoppm.exe"),
        max_pages=2,
        max_pixels=1_000_000,
        max_output_bytes=2,
        deadline=0.01,
    )

    assert result == expected
    assert lifecycle == (["kill", "wait"] if running else [])
