"""Bounded OCR for trusted synthetic scanned PDF documents."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from hashlib import file_digest
from pathlib import Path
from time import monotonic, sleep
from uuid import UUID

from medinexus.core.resource_config import ResourceLimits
from medinexus.knowledge.documents import (
    ContentFingerprint,
    DocumentRecord,
    DocumentVersion,
)
from medinexus.knowledge.identity import TenantScope
from medinexus.knowledge.ocr_extraction import (
    _MAX_OUTPUT_BYTES as _OCR_MAX_OUTPUT_BYTES,
)
from medinexus.knowledge.ocr_extraction import (
    _OCR_SLOT,
    OcrFailure,
    TesseractRuntime,
    _prepare_png,
    _recognize,
    _runtime_paths,
)
from medinexus.knowledge.pdf_extraction import _MAX_SECONDS as _PDF_MAX_SECONDS
from medinexus.knowledge.pdf_extraction import (
    AdministrativeField,
    ExtractedPage,
    PdfExtractionFailure,
    PdfExtractionResult,
    extract_native_pdf,
)
from medinexus.knowledge.permissions import SourceAuthorization
from medinexus.knowledge.sources import SourceRecord

_MAX_OUTPUT_BYTES = 64 * 1024
_MAX_SECONDS = 30.0
_RASTERIZER_SIZE_LIMIT = 16 * 1024 * 1024
_MAX_RASTER_OUTPUT_BYTES = 16 * 1024 * 1024
_RASTER_DPI = 200


class ScannedPdfOcrFailure(StrEnum):
    """Stable rejection codes without document contents or process diagnostics."""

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
    NATIVE_TEXT_PRESENT = "native_text_present"
    RASTERIZER_UNAVAILABLE = "rasterizer_unavailable"
    RASTERIZER_TIMEOUT = "rasterizer_timeout"
    RASTERIZER_FAILED = "rasterizer_failed"
    RASTERIZER_OUTPUT_LIMIT = "rasterizer_output_limit"
    OCR_RUNTIME_UNAVAILABLE = "ocr_runtime_unavailable"
    OCR_BUSY = "ocr_busy"
    OCR_TIMEOUT = "ocr_timeout"
    OCR_FAILED = "ocr_failed"
    OCR_OUTPUT_LIMIT = "ocr_output_limit"


@dataclass(frozen=True, slots=True)
class PdfRasterizerRuntime:
    """Caller-supplied absolute path and digest from local provisioning."""

    executable: Path
    executable_sha256: str


@dataclass(frozen=True, slots=True)
class ScannedPdfOcrResult:
    source_id: UUID
    document_id: UUID
    version_id: UUID
    scope: TenantScope
    content_fingerprint: ContentFingerprint
    pages: tuple[ExtractedPage, ...]
    fields: tuple[AdministrativeField, ...]


def _runtime_path(runtime: PdfRasterizerRuntime) -> Path | None:
    if (
        type(runtime) is not PdfRasterizerRuntime
        or not runtime.executable.is_absolute()
    ):
        return None
    try:
        executable = runtime.executable.resolve(strict=True)
        if executable.name.casefold() != "pdftoppm.exe":
            return None
        if not 0 < executable.stat().st_size <= _RASTERIZER_SIZE_LIMIT:
            return None
        with executable.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != runtime.executable_sha256:
                return None
    except (OSError, RuntimeError):
        return None
    return executable


def _failure(value: object) -> ScannedPdfOcrFailure:
    try:
        return ScannedPdfOcrFailure(str(value))
    except ValueError:
        return ScannedPdfOcrFailure.RASTERIZER_FAILED


def _process_environment(cwd: Path) -> dict[str, str]:
    environment = {"OMP_THREAD_LIMIT": "1"}
    system_root = os.getenv("SystemRoot")
    if system_root:
        environment["SystemRoot"] = system_root
        environment["PATH"] = os.pathsep.join(
            (str(cwd), str(Path(system_root) / "System32"))
        )
    return environment


def _rasterize(
    data: bytes,
    executable: Path,
    *,
    max_pages: int,
    max_output_bytes: int,
    deadline: float,
) -> tuple[bytes, ...] | ScannedPdfOcrFailure:
    if monotonic() >= deadline:
        return ScannedPdfOcrFailure.RASTERIZER_TIMEOUT
    with tempfile.TemporaryDirectory(prefix="medinexus-pdf-ocr-") as directory:
        root = Path(directory)
        input_path = root / "input.pdf"
        prefix = root / "page"
        try:
            input_path.write_bytes(data)
            process = subprocess.Popen(  # noqa: S603 - absolute trusted executable, fixed arguments
                (
                    str(executable),
                    "-png",
                    "-r",
                    str(_RASTER_DPI),
                    "-f",
                    "1",
                    "-l",
                    str(max_pages + 1),
                    str(input_path),
                    str(prefix),
                ),
                cwd=executable.parent,
                env=_process_environment(executable.parent),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                shell=False,
                creationflags=(
                    getattr(subprocess, "CREATE_NO_WINDOW", 0)
                    if sys.platform == "win32"
                    else 0
                ),
            )
        except OSError:
            return ScannedPdfOcrFailure.RASTERIZER_UNAVAILABLE

        try:
            while process.poll() is None:
                files = tuple(root.glob("page-*.png"))
                try:
                    output_size = sum(path.stat().st_size for path in files)
                except OSError:
                    output_size = max_output_bytes + 1
                if output_size > max_output_bytes:
                    process.kill()
                    process.wait()
                    return ScannedPdfOcrFailure.RASTERIZER_OUTPUT_LIMIT
                if monotonic() >= deadline:
                    process.kill()
                    process.wait()
                    return ScannedPdfOcrFailure.RASTERIZER_TIMEOUT
                sleep(0.02)
            if process.returncode != 0:
                return ScannedPdfOcrFailure.RASTERIZER_FAILED
            files = tuple(
                sorted(
                    root.glob("page-*.png"),
                    key=lambda path: int(path.stem.rsplit("-", 1)[1]),
                )
            )
            if not files:
                return ScannedPdfOcrFailure.RASTERIZER_FAILED
            if len(files) > max_pages:
                return ScannedPdfOcrFailure.PAGE_LIMIT
            if sum(path.stat().st_size for path in files) > max_output_bytes:
                return ScannedPdfOcrFailure.RASTERIZER_OUTPUT_LIMIT
            return tuple(path.read_bytes() for path in files)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()


def _ocr_failure(value: OcrFailure) -> ScannedPdfOcrFailure:
    mapping = {
        OcrFailure.RUNTIME_UNAVAILABLE: ScannedPdfOcrFailure.OCR_RUNTIME_UNAVAILABLE,
        OcrFailure.BUSY: ScannedPdfOcrFailure.OCR_BUSY,
        OcrFailure.TIMEOUT: ScannedPdfOcrFailure.OCR_TIMEOUT,
        OcrFailure.PROCESS_FAILED: ScannedPdfOcrFailure.OCR_FAILED,
        OcrFailure.OUTPUT_LIMIT: ScannedPdfOcrFailure.OCR_OUTPUT_LIMIT,
        OcrFailure.NO_TEXT: ScannedPdfOcrFailure.NO_TEXT,
    }
    return mapping.get(value, ScannedPdfOcrFailure.OCR_FAILED)


def extract_scanned_pdf_ocr(
    data: bytes,
    *,
    source: SourceRecord,
    authorization: SourceAuthorization | None,
    document: DocumentRecord,
    version: DocumentVersion,
    trusted_scope: TenantScope,
    evaluation_time: datetime,
    limits: ResourceLimits,
    rasterizer: PdfRasterizerRuntime,
    ocr_runtime: TesseractRuntime,
    max_output_bytes: int = _MAX_OUTPUT_BYTES,
    deadline_seconds: float = _MAX_SECONDS,
) -> ScannedPdfOcrResult | ScannedPdfOcrFailure:
    """Extract trusted synthetic scanned PDF pages through bounded local OCR."""
    if (
        type(max_output_bytes) is not int
        or not 0 < max_output_bytes <= _MAX_OUTPUT_BYTES
        or type(deadline_seconds) not in (int, float)
        or not 0 < deadline_seconds <= _MAX_SECONDS
    ):
        return ScannedPdfOcrFailure.INVALID_INPUT
    native = extract_native_pdf(
        data,
        source=source,
        authorization=authorization,
        document=document,
        version=version,
        trusted_scope=trusted_scope,
        evaluation_time=evaluation_time,
        limits=limits,
        max_output_bytes=max_output_bytes,
        deadline_seconds=min(
            float(deadline_seconds),
            limits.request_timeout_seconds,
            _PDF_MAX_SECONDS,
        ),
    )
    if isinstance(native, PdfExtractionResult):
        return ScannedPdfOcrFailure.NATIVE_TEXT_PRESENT
    if native is not PdfExtractionFailure.OCR_REQUIRED:
        return _failure(native)

    rasterizer_path = _runtime_path(rasterizer)
    if rasterizer_path is None:
        return ScannedPdfOcrFailure.RASTERIZER_UNAVAILABLE
    if _runtime_paths(ocr_runtime) is None:
        return ScannedPdfOcrFailure.OCR_RUNTIME_UNAVAILABLE

    deadline = monotonic() + min(
        float(deadline_seconds), limits.request_timeout_seconds
    )
    pages_png = _rasterize(
        data,
        rasterizer_path,
        max_pages=limits.max_pdf_pages,
        max_output_bytes=_MAX_RASTER_OUTPUT_BYTES,
        deadline=deadline,
    )
    if isinstance(pages_png, ScannedPdfOcrFailure):
        return pages_png

    if not _OCR_SLOT.acquire(blocking=False):
        return ScannedPdfOcrFailure.OCR_BUSY
    try:
        pages: list[ExtractedPage] = []
        fields: list[AdministrativeField] = []
        for page_number, raw_png in enumerate(pages_png, 1):
            prepared = _prepare_png(raw_png, limits.max_image_pixels)
            if isinstance(prepared, OcrFailure):
                return _ocr_failure(prepared)
            extracted = _recognize(
                ocr_runtime,
                prepared,
                deadline,
                min(max_output_bytes, _OCR_MAX_OUTPUT_BYTES),
            )
            if isinstance(extracted, OcrFailure):
                return _ocr_failure(extracted)
            try:
                lines = tuple(
                    line
                    for raw in extracted.decode("utf-8").splitlines()
                    if (line := raw.strip())
                )
            except UnicodeDecodeError:
                return ScannedPdfOcrFailure.OCR_FAILED
            if not lines:
                return ScannedPdfOcrFailure.NO_TEXT
            pages.append(ExtractedPage(page_number, "\n".join(lines)))
            for line in lines:
                label, separator, raw_value = line.partition(":")
                name, value = label.strip().lower(), raw_value.strip()
                if separator and name in {"clinic", "day", "desk", "hours"} and value:
                    fields.append(AdministrativeField(name, value, page_number))
    finally:
        _OCR_SLOT.release()

    return ScannedPdfOcrResult(
        source.source_id,
        document.document_id,
        version.version_id,
        trusted_scope,
        version.content_fingerprint,
        tuple(pages),
        tuple(fields),
    )
