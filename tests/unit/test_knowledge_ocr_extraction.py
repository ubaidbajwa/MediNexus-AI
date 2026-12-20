"""Deterministic tests for PNG OCR gates, result assembly and process cleanup."""

from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from time import monotonic
from typing import Any
from uuid import UUID

import pytest
from PIL import Image, ImageDraw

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
from medinexus.knowledge.sources import SourceRecord

NOW = datetime(2026, 1, 1, tzinfo=UTC)
SCOPE = TenantScope(tenant_id=UUID(int=31), facility_id=UUID(int=32))


def _png(
    *, blank: bool = False, animated: bool = False, format_name: str = "PNG"
) -> bytes:
    with Image.new("L", (32, 32), 255) as image, BytesIO() as stream:
        if not blank:
            ImageDraw.Draw(image).rectangle((5, 5, 20, 20), fill=0)
        if animated:
            with Image.new("L", image.size, 0) as second:
                image.save(stream, format="PNG", save_all=True, append_images=[second])
        else:
            image.save(stream, format=format_name)
        return stream.getvalue()


def _fingerprint(data: bytes) -> ContentFingerprint:
    return ContentFingerprint(sha256=sha256(data).hexdigest(), size_bytes=len(data))


@dataclass(frozen=True)
class _Case:
    data: bytes
    source: SourceRecord
    authorization: SourceAuthorization
    document: DocumentRecord
    version: DocumentVersion
    runtime: ocr.TesseractRuntime
    scope: TenantScope = SCOPE
    limits: ResourceLimits = ResourceLimits()

    def extract(self) -> ocr.PngOcrResult | ocr.OcrFailure:
        return ocr.extract_png_ocr(
            self.data,
            source=self.source,
            authorization=self.authorization,
            document=self.document,
            version=self.version,
            trusted_scope=self.scope,
            evaluation_time=NOW,
            limits=self.limits,
            runtime=self.runtime,
        )

    def with_data(self, data: bytes) -> _Case:
        return replace(
            self,
            data=data,
            version=self.version.model_copy(
                update={"content_fingerprint": _fingerprint(data)}
            ),
        )


@pytest.fixture
def case(tmp_path: Path) -> _Case:
    image = _png()
    source = SourceRecord(
        source_id=UUID(int=33),
        scope=SCOPE,
        source_type=SourceType.SYNTHETIC,
        classification=DataClassification.SYNTHETIC,
        display_name="Synthetic PNG",
        review_owner_id=UUID(int=34),
        freshness_policy=SourceFreshnessPolicy(
            review_interval_seconds=60, max_content_age_seconds=60
        ),
    )
    approved = SourceAuthorization(
        authorization_id=UUID(int=35),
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
        document_id=UUID(int=36),
        source_id=source.source_id,
        scope=SCOPE,
        title="Synthetic notice",
        document_format=DocumentFormat.IMAGE,
        classification=DataClassification.SYNTHETIC,
    )
    version = DocumentVersion(
        version_id=UUID(int=37),
        document_id=document.document_id,
        source_id=source.source_id,
        scope=SCOPE,
        version_number=1,
        classification=DataClassification.SYNTHETIC,
        content_fingerprint=_fingerprint(image),
        acquired_at=NOW,
    )
    runtime = ocr.TesseractRuntime(tmp_path / "tesseract.exe", tmp_path, "", "")
    return _Case(image, source, approved, document, version, runtime)


def test_result_preserves_identity_fields_and_page(
    case: _Case, monkeypatch: pytest.MonkeyPatch
) -> None:
    def recognize(
        _runtime: ocr.TesseractRuntime, pixels: bytes, _deadline: float, _limit: int
    ) -> bytes:
        with Image.open(BytesIO(pixels)) as image:
            assert (image.format, image.size, image.mode) == ("PNG", (32, 32), "L")
            assert image.info == {}
        return b"  Clinic: General OPD\r\n\r\nDay: Monday\nHours: 09:00-11:00\n"

    monkeypatch.setattr(ocr, "_recognize", recognize)
    assert case.extract() == ocr.PngOcrResult(
        case.source.source_id,
        case.document.document_id,
        case.version.version_id,
        SCOPE,
        _fingerprint(case.data),
        (ExtractedPage(1, "Clinic: General OPD\nDay: Monday\nHours: 09:00-11:00"),),
        (
            AdministrativeField("clinic", "General OPD", 1),
            AdministrativeField("day", "Monday", 1),
            AdministrativeField("hours", "09:00-11:00", 1),
        ),
    )


def test_rejected_requests_never_decode_or_start_ocr(
    case: _Case, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unexpected(*_args: object) -> None:
        pytest.fail("An unauthorized or invalid input entered OCR.")

    monkeypatch.setattr(ocr, "_prepare_png", unexpected)
    monkeypatch.setattr(ocr, "_recognize", unexpected)
    other_scope = TenantScope(tenant_id=UUID(int=99), facility_id=SCOPE.facility_id)
    wrong_grant = case.authorization.model_copy(
        update={"permissions": frozenset({PermissionScope.ACCESS})}
    )
    wrong_fingerprint = ContentFingerprint(sha256="ab" * 32, size_bytes=len(case.data))
    wrong_version = case.version.model_copy(
        update={"content_fingerprint": wrong_fingerprint}
    )
    assert replace(case, scope=other_scope).extract() is ocr.OcrFailure.RECORD_MISMATCH
    assert (
        replace(case, authorization=wrong_grant).extract()
        is ocr.OcrFailure.AUTHORIZATION_DENIED
    )
    assert (
        replace(case, version=wrong_version).extract()
        is ocr.OcrFailure.FINGERPRINT_MISMATCH
    )
    oversized = replace(
        case.with_data(case.data.ljust(1025)),
        limits=ResourceLimits(max_upload_bytes=1024),
    )
    assert oversized.extract() is ocr.OcrFailure.INPUT_LIMIT


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (b"not an image", ocr.OcrFailure.UNSUPPORTED_IMAGE),
        (_png(format_name="JPEG"), ocr.OcrFailure.UNSUPPORTED_IMAGE),
        (_png()[:-3], ocr.OcrFailure.INVALID_PNG),
        (_png() + _png(), ocr.OcrFailure.INVALID_PNG),
        (
            _png()[:41] + bytes([_png()[41] ^ 255]) + _png()[42:],
            ocr.OcrFailure.INVALID_PNG,
        ),
        (_png(animated=True), ocr.OcrFailure.UNSUPPORTED_IMAGE),
        (_png(blank=True), ocr.OcrFailure.NO_TEXT),
    ],
)
def test_image_rejections(case: _Case, data: bytes, expected: ocr.OcrFailure) -> None:
    assert case.with_data(data).extract() is expected


@pytest.mark.parametrize(("width", "height"), [(4097, 32), (4096, 2000)])
def test_dimensions_and_pixel_count_checked_before_pillow(
    case: _Case, width: int, height: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unexpected(*_args: object, **_kwargs: object) -> None:
        pytest.fail("Pillow must not open an image over the size limits.")

    monkeypatch.setattr(Image, "open", unexpected)
    header = case.data[:16] + width.to_bytes(4, "big") + height.to_bytes(4, "big")
    assert (
        case.with_data(header + case.data[24:]).extract() is ocr.OcrFailure.IMAGE_LIMIT
    )


def test_missing_runtime_or_language_is_typed_failure(case: _Case) -> None:
    assert case.extract() is ocr.OcrFailure.RUNTIME_UNAVAILABLE
    executable = case.runtime.executable
    executable.write_bytes(b"synthetic executable marker")
    verified = replace(
        case.runtime, executable_sha256=sha256(executable.read_bytes()).hexdigest()
    )
    assert (
        replace(case, runtime=verified).extract() is ocr.OcrFailure.RUNTIME_UNAVAILABLE
    )


@pytest.mark.parametrize(
    ("script", "expected"),
    [
        ("import sys; sys.exit(9)", ocr.OcrFailure.PROCESS_FAILED),
        ("print('x' * 2048)", ocr.OcrFailure.OUTPUT_LIMIT),
        ("import sys; sys.stderr.write('e' * 10000)", ocr.OcrFailure.OUTPUT_LIMIT),
        (
            "import time; print('partial', flush=True); time.sleep(20)",
            ocr.OcrFailure.TIMEOUT,
        ),
    ],
)
def test_process_failures_reap_child_and_discard_partial_output(
    script: str,
    expected: ocr.OcrFailure,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_popen = subprocess.Popen
    children: list[subprocess.Popen[bytes]] = []

    def track(*args: Any, **kwargs: Any) -> subprocess.Popen[bytes]:
        if sys.platform == "win32":
            assert kwargs["creationflags"] == subprocess.CREATE_NO_WINDOW
        else:
            assert kwargs["creationflags"] == 0
        child = real_popen(*args, **kwargs)
        children.append(child)
        return child

    monkeypatch.setattr(subprocess, "Popen", track)
    result = ocr._run_process(
        (sys.executable, "-I", "-B", "-c", script),
        b"",
        tmp_path,
        monotonic() + (1.5 if expected is ocr.OcrFailure.TIMEOUT else 5.0),
        1024,
    )
    assert result is expected
    assert len(children) == 1
    assert children[0].poll() is not None
