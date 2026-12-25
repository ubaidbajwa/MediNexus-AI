"""Offline English OCR for trusted synthetic standalone PNG documents."""

from __future__ import annotations

import os
import subprocess
import sys
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from hashlib import file_digest
from io import BytesIO
from pathlib import Path
from threading import Lock
from time import monotonic
from typing import IO
from uuid import UUID

from PIL import Image

from medinexus.core.resource_config import ResourceLimits
from medinexus.knowledge.documents import (
    ContentFingerprint,
    DocumentFormat,
    DocumentRecord,
    DocumentVersion,
)
from medinexus.knowledge.identity import TenantScope
from medinexus.knowledge.pdf_extraction import (
    AdministrativeField,
    ExtractedPage,
    PdfExtractionFailure,
    _validate_extraction_input,
)
from medinexus.knowledge.permissions import SourceAuthorization
from medinexus.knowledge.sources import SourceRecord

_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_PNG_END = b"\x00\x00\x00\x00IEND\xaeB\x60\x82"
_MAX_DIMENSION = 4_096
_MAX_PIXELS = 8_000_000
_MAX_OUTPUT_BYTES = 64 * 1024
_MAX_DIAGNOSTIC_BYTES = 8 * 1024
_MAX_SECONDS = 15.0
_OCR_SLOT = Lock()
_FIELDS = frozenset({"clinic", "day", "desk", "hours"})


class OcrFailure(StrEnum):
    """Stable failure codes without OCR text or process diagnostics."""

    INVALID_INPUT = "invalid_input"
    UNSUPPORTED_SOURCE = "unsupported_source"
    RECORD_MISMATCH = "record_mismatch"
    AUTHORIZATION_DENIED = "authorization_denied"
    INPUT_LIMIT = "input_limit"
    FINGERPRINT_MISMATCH = "fingerprint_mismatch"
    UNSUPPORTED_IMAGE = "unsupported_image"
    INVALID_PNG = "invalid_png"
    IMAGE_LIMIT = "image_limit"
    RUNTIME_UNAVAILABLE = "runtime_unavailable"
    BUSY = "busy"
    TIMEOUT = "timeout"
    PROCESS_FAILED = "process_failed"
    OUTPUT_LIMIT = "output_limit"
    NO_TEXT = "no_text"


@dataclass(frozen=True, slots=True)
class TesseractRuntime:
    """Caller-supplied paths and fingerprints from verified local provisioning."""

    executable: Path
    tessdata_dir: Path
    executable_sha256: str
    english_model_sha256: str


@dataclass(frozen=True, slots=True)
class UrduTesseractRuntime:
    """Verified local runtime for explicitly selected Urdu scanned PDF OCR."""

    executable: Path
    tessdata_dir: Path
    executable_sha256: str
    urdu_model_sha256: str


@dataclass(frozen=True, slots=True)
class PngOcrResult:
    source_id: UUID
    document_id: UUID
    version_id: UUID
    scope: TenantScope
    content_fingerprint: ContentFingerprint
    pages: tuple[ExtractedPage, ...]
    fields: tuple[AdministrativeField, ...]


def _prepare_png(data: bytes, max_pixels: int) -> bytes | OcrFailure:
    if not data.startswith(_PNG_SIGNATURE):
        return OcrFailure.UNSUPPORTED_IMAGE
    if len(data) < 33 or data[8:16] != b"\x00\x00\x00\x0dIHDR":
        return OcrFailure.INVALID_PNG
    width = int.from_bytes(data[16:20], "big")
    height = int.from_bytes(data[20:24], "big")
    if not width or not height:
        return OcrFailure.INVALID_PNG
    if max(width, height) > _MAX_DIMENSION or width * height > max_pixels:
        return OcrFailure.IMAGE_LIMIT
    if not data.endswith(_PNG_END):
        return OcrFailure.INVALID_PNG

    # Pillow stops verification at the first IEND. Reject any trailing payload,
    # including another PNG that also ends with a valid IEND chunk.
    offset = len(_PNG_SIGNATURE)
    while offset <= len(data) - 12:
        chunk_length = int.from_bytes(data[offset : offset + 4], "big")
        chunk_end = offset + 12 + chunk_length
        if data[offset + 4 : offset + 8] == b"IEND":
            if chunk_length or chunk_end != len(data):
                return OcrFailure.INVALID_PNG
            break
        if chunk_end > len(data):
            return OcrFailure.INVALID_PNG
        offset = chunk_end
    else:
        return OcrFailure.INVALID_PNG

    try:
        with Image.open(BytesIO(data), formats=("PNG",)) as image:
            if (
                getattr(image, "is_animated", False)
                or image.get_format_mimetype() == "image/apng"
                or image.mode not in {"1", "L", "RGB"}
            ):
                return OcrFailure.UNSUPPORTED_IMAGE
            image.verify()
        with (
            Image.open(BytesIO(data), formats=("PNG",)) as image,
            image.convert("L") as gray,
            BytesIO() as stream,
        ):
            minimum, maximum = gray.getextrema()
            if minimum == maximum:
                return OcrFailure.NO_TEXT
            # Leptonica decodes PNG stdin in memory on Windows.
            gray.info.clear()
            gray.save(stream, format="PNG", compress_level=1)
            return stream.getvalue()
    except Image.DecompressionBombError:
        return OcrFailure.IMAGE_LIMIT
    except (OSError, SyntaxError, ValueError):
        return OcrFailure.INVALID_PNG


def _runtime_paths(
    runtime: TesseractRuntime | UrduTesseractRuntime,
) -> tuple[Path, Path] | None:
    if not runtime.executable.is_absolute() or not runtime.tessdata_dir.is_absolute():
        return None
    try:
        executable = runtime.executable.resolve(strict=True)
        tessdata = runtime.tessdata_dir.resolve(strict=True)
        if executable.name.casefold() not in {"tesseract", "tesseract.exe"}:
            return None
        if isinstance(runtime, UrduTesseractRuntime):
            model, model_sha256 = "urd.traineddata", runtime.urdu_model_sha256
        else:
            model, model_sha256 = "eng.traineddata", runtime.english_model_sha256
        for path, expected, ceiling in (
            (executable, runtime.executable_sha256, 16 * 1024 * 1024),
            (tessdata / model, model_sha256, 8 * 1024 * 1024),
        ):
            if not path.is_file() or not 0 < path.stat().st_size <= ceiling:
                return None
            with path.open("rb") as stream:
                if file_digest(stream, "sha256").hexdigest() != expected:
                    return None
    except (OSError, RuntimeError):
        return None
    return executable, tessdata


def _write_image(pipe: IO[bytes], png: bytes) -> bytes:
    with pipe:
        pipe.write(png)
    return b""


def _run_process(
    command: tuple[str, ...],
    png: bytes,
    cwd: Path,
    deadline: float,
    max_output_bytes: int,
) -> bytes | OcrFailure:
    if monotonic() >= deadline:
        return OcrFailure.TIMEOUT
    env = {"OMP_THREAD_LIMIT": "1"}
    system_root = os.getenv("SystemRoot")
    if system_root:
        env["SystemRoot"] = system_root
        env["PATH"] = os.pathsep.join((str(cwd), str(Path(system_root) / "System32")))
    creation_flags = 0
    if sys.platform == "win32":
        creation_flags = subprocess.CREATE_NO_WINDOW
    try:
        with (
            subprocess.Popen(  # noqa: S603 — absolute trusted executable, fixed arguments
                command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=cwd,
                env=env,
                shell=False,
                creationflags=creation_flags,
            ) as process,
            ThreadPoolExecutor(max_workers=3) as threads,
        ):
            try:
                if (
                    process.stdin is None
                    or process.stdout is None
                    or process.stderr is None
                ):
                    return OcrFailure.PROCESS_FAILED
                writer = threads.submit(_write_image, process.stdin, png)
                output = threads.submit(process.stdout.read, max_output_bytes + 1)
                diagnostics = threads.submit(
                    process.stderr.read, _MAX_DIAGNOSTIC_BYTES + 1
                )
                pending = {writer, output, diagnostics}
                while pending:
                    finished, pending = wait(
                        pending,
                        timeout=max(0.0, deadline - monotonic()),
                        return_when=FIRST_COMPLETED,
                    )
                    if not finished:
                        return OcrFailure.TIMEOUT
                    if (
                        output in finished and len(output.result()) > max_output_bytes
                    ) or (
                        diagnostics in finished
                        and len(diagnostics.result()) > _MAX_DIAGNOSTIC_BYTES
                    ):
                        return OcrFailure.OUTPUT_LIMIT
                if process.wait(timeout=max(0.0, deadline - monotonic())):
                    return OcrFailure.PROCESS_FAILED
                writer.result()
                if monotonic() >= deadline:
                    return OcrFailure.TIMEOUT
                return output.result()
            finally:
                # Close the child side of the pipes before joining the I/O threads.
                if process.poll() is None:
                    process.kill()
                process.wait()
    except subprocess.TimeoutExpired:
        return OcrFailure.TIMEOUT
    except OSError:
        return OcrFailure.PROCESS_FAILED


def _recognize(
    runtime: TesseractRuntime | UrduTesseractRuntime,
    png: bytes,
    deadline: float,
    max_output_bytes: int,
) -> bytes | OcrFailure:
    paths = _runtime_paths(runtime)
    if paths is None:
        return OcrFailure.RUNTIME_UNAVAILABLE
    executable, tessdata = paths
    return _run_process(
        (
            str(executable),
            "stdin",
            "stdout",
            "--tessdata-dir",
            str(tessdata),
            "-l",
            "urd" if isinstance(runtime, UrduTesseractRuntime) else "eng",
            "--oem",
            "1",
            "--psm",
            "6",
            "--dpi",
            "300",
        ),
        png,
        executable.parent,
        deadline,
        max_output_bytes,
    )


def extract_png_ocr(
    data: bytes,
    *,
    source: SourceRecord,
    authorization: SourceAuthorization | None,
    document: DocumentRecord,
    version: DocumentVersion,
    trusted_scope: TenantScope,
    evaluation_time: datetime,
    limits: ResourceLimits,
    runtime: TesseractRuntime,
    max_output_bytes: int = _MAX_OUTPUT_BYTES,
    deadline_seconds: float = _MAX_SECONDS,
) -> PngOcrResult | OcrFailure:
    """Extract one synthetic PNG using a trusted, explicitly configured runtime."""
    if (
        type(runtime) is not TesseractRuntime
        or type(max_output_bytes) is not int
        or not 0 < max_output_bytes <= _MAX_OUTPUT_BYTES
        or type(deadline_seconds) not in (int, float)
        or not 0 < deadline_seconds <= _MAX_SECONDS
    ):
        return OcrFailure.INVALID_INPUT
    verified = _validate_extraction_input(
        data,
        source=source,
        authorization=authorization,
        document=document,
        version=version,
        trusted_scope=trusted_scope,
        evaluation_time=evaluation_time,
        limits=limits,
        document_format=DocumentFormat.IMAGE,
    )
    if isinstance(verified, PdfExtractionFailure):
        return OcrFailure(verified.value)
    if not _OCR_SLOT.acquire(blocking=False):
        return OcrFailure.BUSY
    try:
        deadline = monotonic() + min(deadline_seconds, limits.ocr_timeout_seconds)
        png = _prepare_png(data, min(_MAX_PIXELS, limits.max_image_pixels))
        if isinstance(png, OcrFailure):
            return png
        extracted = _recognize(runtime, png, deadline, max_output_bytes)
    finally:
        _OCR_SLOT.release()
    if isinstance(extracted, OcrFailure):
        return extracted
    try:
        lines = tuple(
            line
            for raw in extracted.decode("utf-8").splitlines()
            if (line := raw.strip())
        )
    except UnicodeDecodeError:
        return OcrFailure.PROCESS_FAILED
    if not lines:
        return OcrFailure.NO_TEXT
    fields = []
    for line in lines:
        label, separator, raw_value = line.partition(":")
        name, value = label.strip().lower(), raw_value.strip()
        if separator and name in _FIELDS and value:
            fields.append(AdministrativeField(name, value, 1))
    return PngOcrResult(
        verified.source_id,
        verified.document_id,
        verified.version_id,
        verified.scope,
        verified.content_fingerprint,
        (ExtractedPage(1, "\n".join(lines)),),
        tuple(fields),
    )
