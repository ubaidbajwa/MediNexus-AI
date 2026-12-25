"""Bounded OCR for trusted synthetic scanned PDF documents."""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from hashlib import file_digest
from io import BytesIO
from math import isqrt
from pathlib import Path
from stat import S_ISREG
from time import monotonic, sleep
from uuid import UUID

from PIL import Image

from medinexus.core.resource_config import ResourceLimits
from medinexus.knowledge.documents import (
    ContentFingerprint,
    DocumentRecord,
    DocumentVersion,
)
from medinexus.knowledge.identity import TenantScope
from medinexus.knowledge.ocr_extraction import (
    _FIELDS,
    _MAX_DIMENSION,
    _MAX_OUTPUT_BYTES,
    _MAX_PIXELS,
    _OCR_SLOT,
    OcrFailure,
    TesseractRuntime,
    UrduTesseractRuntime,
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

_MAX_SECONDS = 30.0
_RASTERIZER_SIZE_LIMIT = 16 * 1024 * 1024
_MAX_RASTER_OUTPUT_BYTES = 16 * 1024 * 1024
_RASTER_POLL_SECONDS = 0.02
_RASTER_REAP_SECONDS = 1.0
_CLOCK_TIME = r"(?:[01][0-9]|2[0-3]):[0-5][0-9]"
_HOURS_RANGE = re.compile(rf"({_CLOCK_TIME})[ \t]*-[ \t]*({_CLOCK_TIME})")
_URDU_FIELD_NAMES = {
    "کلینک": "clinic",
    "دن": "day",
    "ڈیسک": "desk",
    "اوقات": "hours",
}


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
        if not executable.is_file() or not (
            0 < executable.stat().st_size <= _RASTERIZER_SIZE_LIMIT
        ):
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
    max_pixels: int,
    max_output_bytes: int,
    deadline: float,
) -> tuple[bytes, ...] | ScannedPdfOcrFailure:
    if monotonic() >= deadline:
        return ScannedPdfOcrFailure.RASTERIZER_TIMEOUT
    # Bound the longest side so any aspect ratio fits the pixel budget.
    max_side = min(_MAX_DIMENSION, isqrt(max_pixels))
    with tempfile.TemporaryDirectory(prefix="medinexus-pdf-ocr-") as directory:
        root = Path(directory)
        input_path = root / "input.pdf"
        prefix = root / "page"
        input_path.write_bytes(data)
        if monotonic() >= deadline:
            return ScannedPdfOcrFailure.RASTERIZER_TIMEOUT
        try:
            process = subprocess.Popen(  # noqa: S603 - absolute trusted executable, fixed arguments
                (
                    str(executable),
                    "-png",
                    "-scale-to",
                    str(max_side),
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
            while True:
                if monotonic() >= deadline:
                    return ScannedPdfOcrFailure.RASTERIZER_TIMEOUT
                returncode = process.poll()
                files = tuple(root.glob("page-*.png"))
                if len(files) > max_pages:
                    return ScannedPdfOcrFailure.PAGE_LIMIT
                output_size = 0
                for path in files:
                    info = path.lstat()
                    if not S_ISREG(info.st_mode):
                        return ScannedPdfOcrFailure.RASTERIZER_FAILED
                    output_size += info.st_size
                if output_size > max_output_bytes:
                    return ScannedPdfOcrFailure.RASTERIZER_OUTPUT_LIMIT
                if returncode is not None:
                    break
                sleep(min(_RASTER_POLL_SECONDS, max(0.0, deadline - monotonic())))
            if returncode or not files:
                return ScannedPdfOcrFailure.RASTERIZER_FAILED
            numbered_paths: dict[int, Path] = {}
            for path in files:
                suffix = path.stem.removeprefix("page-")
                if not (
                    0 < len(suffix) <= 3 and suffix.isascii() and suffix.isdecimal()
                ):
                    return ScannedPdfOcrFailure.RASTERIZER_FAILED
                numbered_paths[int(suffix)] = path
            if numbered_paths.keys() != set(range(1, len(files) + 1)):
                return ScannedPdfOcrFailure.RASTERIZER_FAILED
            pages = []
            remaining = max_output_bytes
            for number in range(1, len(files) + 1):
                with numbered_paths[number].open("rb") as stream:
                    page = stream.read(remaining + 1)
                if not page:
                    return ScannedPdfOcrFailure.RASTERIZER_FAILED
                if len(page) > remaining:
                    return ScannedPdfOcrFailure.RASTERIZER_OUTPUT_LIMIT
                pages.append(page)
                remaining -= len(page)
            if monotonic() >= deadline:
                return ScannedPdfOcrFailure.RASTERIZER_TIMEOUT
            return tuple(pages)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=_RASTER_REAP_SECONDS)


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


def _canonical_field_value(name: str, value: str) -> str:
    """Remove OCR spacing around the dash of a complete 24-hour range."""
    if name == "hours" and (match := _HOURS_RANGE.fullmatch(value)):
        start, end = match.groups()
        return f"{start}-{end}"
    return value


def _page_fields(
    lines: tuple[str, ...], page_number: int, *, urdu: bool
) -> tuple[AdministrativeField, ...]:
    fields = []
    for line in lines:
        label, separator, raw_value = line.partition(":")
        name, value = label.strip().lower(), raw_value.strip()
        if urdu:
            name = _URDU_FIELD_NAMES.get(name, "")
        if separator and name in _FIELDS and value:
            fields.append(
                AdministrativeField(
                    name, _canonical_field_value(name, value), page_number
                )
            )
    return tuple(fields)


def _rotate_prepared_png(png: bytes, rotation: Image.Transpose) -> bytes:
    with (
        Image.open(BytesIO(png), formats=("PNG",)) as image,
        image.transpose(rotation) as rotated,
        BytesIO() as output,
    ):
        rotated.save(output, format="PNG", compress_level=1)
        return output.getvalue()


def _recognize_page(
    runtime: TesseractRuntime | UrduTesseractRuntime,
    prepared: bytes,
    page_number: int,
    deadline: float,
    remaining: int,
) -> tuple[ExtractedPage, tuple[AdministrativeField, ...], int] | ScannedPdfOcrFailure:
    original_text = ""
    recovered: tuple[str, tuple[AdministrativeField, ...]] | None = None
    # Accept a sideways retry only when one quarter turn yields fields.
    for rotation in (None, Image.Transpose.ROTATE_90, Image.Transpose.ROTATE_270):
        if monotonic() >= deadline:
            return ScannedPdfOcrFailure.OCR_TIMEOUT
        if remaining <= 0:
            return ScannedPdfOcrFailure.OCR_OUTPUT_LIMIT
        try:
            png = (
                prepared
                if rotation is None
                else _rotate_prepared_png(prepared, rotation)
            )
            extracted = _recognize(runtime, png, deadline, remaining)
            if isinstance(extracted, OcrFailure):
                return _ocr_failure(extracted)
            remaining -= len(extracted)
            if remaining < 0:
                return ScannedPdfOcrFailure.OCR_OUTPUT_LIMIT
            lines = tuple(
                line
                for raw in extracted.decode("utf-8").splitlines()
                if (line := raw.strip())
            )
        except (OSError, ValueError):
            return ScannedPdfOcrFailure.OCR_FAILED
        text = "\n".join(lines)
        fields = _page_fields(
            lines, page_number, urdu=isinstance(runtime, UrduTesseractRuntime)
        )
        if rotation is None:
            if fields:
                return ExtractedPage(page_number, text), fields, remaining
            original_text = text
        elif fields:
            if recovered is not None:
                return ScannedPdfOcrFailure.OCR_FAILED
            recovered = text, fields
    if recovered is not None:
        text, fields = recovered
        return ExtractedPage(page_number, text), fields, remaining
    if original_text:
        return ExtractedPage(page_number, original_text), (), remaining
    return ScannedPdfOcrFailure.NO_TEXT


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
    ocr_runtime: TesseractRuntime | UrduTesseractRuntime,
    max_output_bytes: int = _MAX_OUTPUT_BYTES,
    deadline_seconds: float = _MAX_SECONDS,
) -> ScannedPdfOcrResult | ScannedPdfOcrFailure:
    """Extract trusted synthetic scanned PDF pages through bounded local OCR."""
    if (
        type(limits) is not ResourceLimits
        or type(ocr_runtime) not in (TesseractRuntime, UrduTesseractRuntime)
        or type(max_output_bytes) is not int
        or not 0 < max_output_bytes <= _MAX_OUTPUT_BYTES
        or type(deadline_seconds) not in (int, float)
        or not 0 < deadline_seconds <= _MAX_SECONDS
    ):
        return ScannedPdfOcrFailure.INVALID_INPUT
    deadline = monotonic() + min(deadline_seconds, limits.request_timeout_seconds)
    native_budget = min(deadline - monotonic(), _PDF_MAX_SECONDS)
    if native_budget <= 0:
        return ScannedPdfOcrFailure.WORKER_TIMEOUT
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
        deadline_seconds=native_budget,
    )
    if monotonic() >= deadline:
        return ScannedPdfOcrFailure.WORKER_TIMEOUT
    if isinstance(native, PdfExtractionResult):
        return ScannedPdfOcrFailure.NATIVE_TEXT_PRESENT
    if native is not PdfExtractionFailure.OCR_REQUIRED:
        return _failure(native)

    rasterizer_path = _runtime_path(rasterizer)
    if rasterizer_path is None:
        return ScannedPdfOcrFailure.RASTERIZER_UNAVAILABLE
    if _runtime_paths(ocr_runtime) is None:
        return ScannedPdfOcrFailure.OCR_RUNTIME_UNAVAILABLE

    if not _OCR_SLOT.acquire(blocking=False):
        return ScannedPdfOcrFailure.OCR_BUSY
    try:
        max_pixels = min(limits.max_image_pixels, _MAX_PIXELS)
        try:
            pages_png = _rasterize(
                data,
                rasterizer_path,
                max_pages=limits.max_pdf_pages,
                max_pixels=max_pixels,
                max_output_bytes=_MAX_RASTER_OUTPUT_BYTES,
                deadline=deadline,
            )
        except (OSError, subprocess.TimeoutExpired):
            return ScannedPdfOcrFailure.RASTERIZER_FAILED
        if isinstance(pages_png, ScannedPdfOcrFailure):
            return pages_png

        ocr_deadline = min(deadline, monotonic() + limits.ocr_timeout_seconds)
        remaining = max_output_bytes
        pages: list[ExtractedPage] = []
        fields: list[AdministrativeField] = []
        for page_number, raw_png in enumerate(pages_png, 1):
            if monotonic() >= ocr_deadline:
                return ScannedPdfOcrFailure.OCR_TIMEOUT
            if remaining == 0:
                return ScannedPdfOcrFailure.OCR_OUTPUT_LIMIT
            prepared = _prepare_png(raw_png, max_pixels)
            if isinstance(prepared, OcrFailure):
                return _ocr_failure(prepared)
            recognized = _recognize_page(
                ocr_runtime, prepared, page_number, ocr_deadline, remaining
            )
            if isinstance(recognized, ScannedPdfOcrFailure):
                return recognized
            page, page_fields, remaining = recognized
            pages.append(page)
            fields.extend(page_fields)
        if monotonic() >= ocr_deadline:
            return ScannedPdfOcrFailure.OCR_TIMEOUT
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
