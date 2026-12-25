"""Opt-in English OCR evaluation with locally provisioned engines and tessdata."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from time import monotonic, perf_counter
from uuid import UUID

import pytest
from PIL import Image, ImageDraw, ImageFont

from medinexus.core.resource_config import ResourceLimits
from medinexus.knowledge import ocr_extraction as ocr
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
from medinexus.knowledge.pdf_extraction import AdministrativeField, ExtractedPage
from medinexus.knowledge.permissions import SourceAuthorization
from medinexus.knowledge.scanned_pdf_ocr import (
    PdfRasterizerRuntime,
    ScannedPdfOcrFailure,
    ScannedPdfOcrResult,
    extract_scanned_pdf_ocr,
)
from medinexus.knowledge.sources import SourceRecord

NOW = datetime(2026, 1, 1, tzinfo=UTC)
OPD_TEXT = "Clinic: General OPD\nDay: Monday\nHours: 09:00-11:00"
OPD_FIELDS = (
    AdministrativeField("clinic", "General OPD", 1),
    AdministrativeField("day", "Monday", 1),
    AdministrativeField("hours", "09:00-11:00", 1),
)


@pytest.fixture(scope="module")
def runtime() -> ocr.TesseractRuntime:
    keys = (
        "MEDINEXUS_TESSERACT_EXE",
        "MEDINEXUS_TESSDATA_DIR",
        "MEDINEXUS_TESSERACT_SHA256",
        "MEDINEXUS_TESSDATA_ENG_SHA256",
    )
    values = [os.getenv(key, "") for key in keys]
    if not any(values):
        pytest.skip(
            "Set the four MEDINEXUS Tesseract provisioning variables for this test."
        )
    assert all(values), f"Set all OCR provisioning variables: {', '.join(keys)}"
    executable, tessdata, executable_sha, model_sha = values
    return ocr.TesseractRuntime(
        Path(executable), Path(tessdata), executable_sha, model_sha
    )


@pytest.fixture(scope="module")
def rasterizer() -> PdfRasterizerRuntime:
    executable = os.getenv("MEDINEXUS_PDFTOPPM_EXE", "")
    digest = os.getenv("MEDINEXUS_PDFTOPPM_SHA256", "")
    if not executable and not digest:
        pytest.skip("Set MEDINEXUS_PDFTOPPM_EXE and MEDINEXUS_PDFTOPPM_SHA256.")
    if not executable or not digest:
        pytest.fail("Set both Poppler provisioning variables.", pytrace=False)
    return PdfRasterizerRuntime(Path(executable), digest)


def _render(label: str) -> bytes:
    # Artwork and reference transcripts are authored independently.
    lines = {
        "A": ("Clinic: General OPD", "Day: Monday", "Hours: 09:00-11:00"),
        "B": ("Desk: Records", "Hours: 10:00-14:00"),
        "C": ("Clinic: General OPD", "Day: Monday", "Hours: 09:00-11:00"),
        "D": (),
    }[label]
    with Image.new("L", (1000, 360), 255) as image, BytesIO() as output:
        draw = ImageDraw.Draw(image)
        font = ImageFont.load_default(size=52)
        for index, line in enumerate(lines):
            draw.text((75, 55 + index * 82), line, font=font, fill=0)
        if label == "C":
            with image.rotate(
                3, resample=Image.Resampling.BICUBIC, fillcolor=255
            ) as rotated:
                rotated.save(output, format="PNG")
        else:
            image.save(output, format="PNG")
        return output.getvalue()


def _error_rate(expected: list[str], actual: list[str]) -> float:
    costs = list(range(len(actual) + 1))
    for index, reference in enumerate(expected, start=1):
        next_costs = [index]
        for offset, recognized in enumerate(actual, start=1):
            next_costs.append(
                min(
                    next_costs[-1] + 1,
                    costs[offset] + 1,
                    costs[offset - 1] + (reference != recognized),
                )
            )
        costs = next_costs
    return costs[-1] / len(expected)


def test_engine_startup(runtime: ocr.TesseractRuntime) -> None:
    paths = ocr._runtime_paths(runtime)
    assert paths is not None
    executable, _ = paths
    start = perf_counter()
    version = ocr._run_process(
        (str(executable), "--version"), b"", executable.parent, monotonic() + 5, 8192
    )
    assert (
        isinstance(version, bytes)
        and version.splitlines()[0].strip() == b"tesseract 5.5.5"
    )
    print(
        f"OCR first-process version startup: {1000 * (perf_counter() - start):.1f} ms"
    )


def _evaluation_records(
    data: bytes, document_format: DocumentFormat, offset: int
) -> tuple[SourceRecord, SourceAuthorization, DocumentRecord, DocumentVersion]:
    scope = TenantScope(tenant_id=UUID(int=offset), facility_id=UUID(int=offset + 1))
    source = SourceRecord(
        source_id=UUID(int=offset + 2),
        scope=scope,
        source_type=SourceType.SYNTHETIC,
        classification=DataClassification.SYNTHETIC,
        display_name="Synthetic evaluation notice",
        review_owner_id=UUID(int=offset + 3),
        freshness_policy=SourceFreshnessPolicy(
            review_interval_seconds=60, max_content_age_seconds=60
        ),
    )
    grant = SourceAuthorization(
        authorization_id=UUID(int=offset + 4),
        source_id=source.source_id,
        scope=scope,
        status=AuthorizationStatus.APPROVED,
        permissions=frozenset({PermissionScope.EXTRACTION}),
        authority_reference="evaluation-authority",
        evidence_reference="evaluation-evidence",
        granted_at=NOW,
        reviewed_at=NOW,
    )
    document = DocumentRecord(
        document_id=UUID(int=offset + 5),
        source_id=source.source_id,
        scope=scope,
        title="Synthetic evaluation notice",
        document_format=document_format,
        classification=DataClassification.SYNTHETIC,
    )
    fingerprint = ContentFingerprint(
        sha256=sha256(data).hexdigest(), size_bytes=len(data)
    )
    version = DocumentVersion(
        version_id=UUID(int=offset + 6),
        document_id=document.document_id,
        source_id=source.source_id,
        scope=scope,
        version_number=1,
        classification=DataClassification.SYNTHETIC,
        content_fingerprint=fingerprint,
        acquired_at=NOW,
    )
    return source, grant, document, version


@pytest.mark.parametrize(
    ("label", "expected_text", "expected_fields"),
    [
        ("A", OPD_TEXT, OPD_FIELDS),
        (
            "B",
            "Desk: Records\nHours: 10:00-14:00",
            (
                AdministrativeField("desk", "Records", 1),
                AdministrativeField("hours", "10:00-14:00", 1),
            ),
        ),
        ("C", OPD_TEXT, OPD_FIELDS),
        ("D", "", ()),
    ],
)
def test_synthetic_engine_evaluation(
    label: str,
    expected_text: str,
    expected_fields: tuple[AdministrativeField, ...],
    runtime: ocr.TesseractRuntime,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    data = _render(label)
    source, grant, document, version = _evaluation_records(
        data, DocumentFormat.IMAGE, 200 if label == "B" else 100
    )
    scope = source.scope
    fingerprint = version.content_fingerprint
    recognize = ocr._run_process
    elapsed: list[float] = []

    def measured(
        command: tuple[str, ...],
        png: bytes,
        cwd: Path,
        deadline: float,
        max_output_bytes: int,
    ) -> bytes | ocr.OcrFailure:
        started = perf_counter()
        result = recognize(command, png, cwd, deadline, max_output_bytes)
        elapsed.append(1000 * (perf_counter() - started))
        return result

    monkeypatch.setattr(ocr, "_run_process", measured)
    started = perf_counter()
    result = ocr.extract_png_ocr(
        data,
        source=source,
        authorization=grant,
        document=document,
        version=version,
        trusted_scope=scope,
        evaluation_time=NOW,
        limits=ResourceLimits(),
        runtime=runtime,
    )
    end_to_end = 1000 * (perf_counter() - started)
    if label == "D":
        assert result is ocr.OcrFailure.NO_TEXT and not elapsed
        print(
            f"OCR D: blank rejected before process start; "
            f"end-to-end={end_to_end:.1f} ms"
        )
        return

    assert isinstance(result, ocr.PngOcrResult)
    assert (result.source_id, result.document_id, result.version_id, result.scope) == (
        source.source_id,
        document.document_id,
        version.version_id,
        scope,
    )
    assert result.content_fingerprint == fingerprint
    assert tuple(page.page_number for page in result.pages) == (1,)
    assert all(field.page_number == 1 for field in result.fields)
    assert len(elapsed) == 1
    actual = result.pages[0].text
    exact_fields = sum(field in result.fields for field in expected_fields)
    anchors = sum(
        any(
            field.name == expected.name and field.page_number == expected.page_number
            for field in result.fields
        )
        for expected in expected_fields
    )
    cer = _error_rate(list(expected_text), list(actual))
    wer = _error_rate(expected_text.split(), actual.split())
    print(
        f"OCR {label}: {actual!r}; CER={cer:.2%}; WER={wer:.2%}; "
        f"fields={exact_fields}/{len(expected_fields)}; "
        f"anchors={anchors}/{len(expected_fields)}; "
        f"recognition={elapsed[0]:.1f} ms; end-to-end={end_to_end:.1f} ms"
    )
    if label in {"A", "B"}:
        assert actual == expected_text
        assert result.fields == expected_fields


def test_synthetic_scanned_pdf_engine_evaluation(
    rasterizer: PdfRasterizerRuntime,
    runtime: ocr.TesseractRuntime,
) -> None:
    with Image.new("L", (1000, 360), 255) as image, BytesIO() as output:
        draw = ImageDraw.Draw(image)
        font = ImageFont.load_default(size=52)
        draw.text((75, 55), "Desk: Reception", font=font, fill=0)
        draw.text((75, 137), "Hours: 08:00-12:00", font=font, fill=0)
        image.save(
            output,
            format="PDF",
            resolution=150,
            creationDate=NOW.utctimetuple(),
            modDate=NOW.utctimetuple(),
        )
        data = output.getvalue()
    source, grant, document, version = _evaluation_records(
        data, DocumentFormat.PDF, 300
    )

    def extract(scope: TenantScope) -> ScannedPdfOcrResult | ScannedPdfOcrFailure:
        return extract_scanned_pdf_ocr(
            data,
            source=source,
            authorization=grant,
            document=document,
            version=version,
            trusted_scope=scope,
            evaluation_time=NOW,
            limits=ResourceLimits(),
            rasterizer=rasterizer,
            ocr_runtime=runtime,
        )

    result = extract(source.scope)
    assert result == ScannedPdfOcrResult(
        source_id=source.source_id,
        document_id=document.document_id,
        version_id=version.version_id,
        scope=source.scope,
        content_fingerprint=version.content_fingerprint,
        # Preserve the pinned engines' transcript separately from the hours field.
        pages=(ExtractedPage(1, "Desk: Reception\nHours: 08:00- 12:00"),),
        fields=(
            AdministrativeField("desk", "Reception", 1),
            AdministrativeField("hours", "08:00-12:00", 1),
        ),
    )
    assert extract(source.scope) == result
    other_scope = TenantScope(tenant_id=UUID(int=400), facility_id=UUID(int=401))
    assert extract(other_scope) is ScannedPdfOcrFailure.RECORD_MISMATCH
