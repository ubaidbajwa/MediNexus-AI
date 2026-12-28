"""Bounded indexing and SQLite storage for local synthetic hospital onboarding."""

from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from html.parser import HTMLParser
from json import dumps
from pathlib import Path
from sqlite3 import Connection, connect
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import BaseModel, ConfigDict, Field

from medinexus.core.resource_config import ResourceLimits
from medinexus.knowledge.document_answers import DocumentChunk, build_chunks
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
from medinexus.knowledge.ocr_extraction import TesseractRuntime
from medinexus.knowledge.pdf_extraction import (
    PdfExtractionFailure,
    _validate_extraction_input,
    extract_native_pdf,
)
from medinexus.knowledge.permissions import SourceAuthorization
from medinexus.knowledge.scanned_pdf_ocr import (
    PdfRasterizerRuntime,
    ScannedPdfOcrFailure,
    extract_scanned_pdf_ocr,
)
from medinexus.knowledge.sources import SourceRecord
from medinexus.knowledge.visitor_faq import parse_visiting_hours

_LIFETIME = 86_400
_MAX_HOSPITALS = 16
_LIMITS = ResourceLimits()
_POLICY = SourceFreshnessPolicy(
    review_interval_seconds=_LIFETIME, max_content_age_seconds=_LIFETIME
)


@dataclass(frozen=True, slots=True)
class IndexedDocument:
    title: str
    source_id: UUID
    document_id: UUID
    version_id: UUID
    fingerprint: ContentFingerprint

    def publication_identity(self) -> "PublicationIdentity":
        return PublicationIdentity(
            source_id=self.source_id,
            document_id=self.document_id,
            version_id=self.version_id,
            sha256=self.fingerprint.sha256,
        )


class PublicationIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: UUID
    document_id: UUID
    version_id: UUID
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


@dataclass(frozen=True, slots=True)
class IndexedHospital:
    origin: str
    document: IndexedDocument
    expires_at: datetime
    visitor_hours: tuple[str, str] | None
    visitor_section: str
    chunks: tuple[DocumentChunk, ...]


@dataclass(frozen=True, slots=True)
class HospitalSummary:
    slug: str
    origin: str
    document_title: str
    publication: PublicationIdentity
    published: bool


@dataclass(frozen=True, slots=True)
class ScannedUploadRuntime:
    rasterizer: PdfRasterizerRuntime
    recognizer: TesseractRuntime


class HospitalIndex:
    """Publish complete records atomically and isolate lookup by hospital slug."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def _connect(self) -> Connection:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        connection = connect(self._path, timeout=2)
        try:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS hospitals (
                    slug TEXT PRIMARY KEY, origin TEXT NOT NULL, expires TEXT NOT NULL,
                    first_window TEXT NOT NULL, second_window TEXT NOT NULL,
                    title TEXT NOT NULL, section TEXT NOT NULL, source TEXT NOT NULL,
                    document TEXT NOT NULL, version TEXT NOT NULL, sha TEXT NOT NULL,
                    size INTEGER NOT NULL
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS hospital_chunks (
                    slug TEXT NOT NULL, version TEXT NOT NULL,
                    position INTEGER NOT NULL,
                    heading TEXT NOT NULL, passage TEXT NOT NULL, page INTEGER,
                    PRIMARY KEY (slug, position)
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS hospital_publication (
                    slug TEXT PRIMARY KEY, intake_digest TEXT NOT NULL,
                    published INTEGER NOT NULL CHECK (published IN (0, 1))
                )"""
            )
        except BaseException:
            connection.close()
            raise
        return connection

    def list_hospitals(self, slug: str | None = None) -> tuple[HospitalSummary, ...]:
        """List metadata within the caller's scope, including expired documents."""
        with closing(self._connect()) as connection, connection:
            connection.execute("BEGIN")
            rows = (
                connection.execute("SELECT slug FROM hospitals ORDER BY slug")
                if slug is None
                else connection.execute(
                    "SELECT slug FROM hospitals WHERE slug = ?", (slug,)
                )
            )
            summaries = []
            for (row_slug,) in rows:
                hospital = self._read(connection, row_slug)
                if hospital is not None:
                    summaries.append(
                        HospitalSummary(
                            row_slug,
                            hospital.origin,
                            hospital.document.title,
                            hospital.document.publication_identity(),
                            self._is_published(connection, row_slug, hospital),
                        )
                    )
            return tuple(summaries)

    def get(self, slug: str) -> IndexedHospital | None:
        with closing(self._connect()) as connection, connection:
            connection.execute("BEGIN")
            hospital = self._read(connection, slug)
            if hospital is not None and self._is_published(connection, slug, hospital):
                return hospital
            return None

    def get_staged(self, slug: str) -> IndexedHospital | None:
        with closing(self._connect()) as connection, connection:
            connection.execute("BEGIN")
            return self._read(connection, slug)

    @staticmethod
    def _read(connection: Connection, slug: str) -> IndexedHospital | None:
        row = connection.execute(
            """SELECT origin, expires, first_window, second_window, title, section,
                          source, document, version, sha, size
                   FROM hospitals WHERE slug = ?""",
            (slug,),
        ).fetchone()
        if row is None:
            return None
        (
            origin,
            expires,
            first,
            second,
            title,
            section,
            source,
            doc,
            ver,
            sha,
            size,
        ) = row
        chunks = tuple(
            DocumentChunk(heading, passage, page)
            for heading, passage, page in connection.execute(
                """SELECT heading, passage, page FROM hospital_chunks
                       WHERE slug = ? AND version = ? ORDER BY position""",
                (slug, ver),
            )
        )
        try:
            expires_at = datetime.fromisoformat(expires)
            identity = IndexedDocument(
                title,
                UUID(source),
                UUID(doc),
                UUID(ver),
                ContentFingerprint(sha256=sha, size_bytes=size),
            )
        except (AttributeError, TypeError, ValueError):
            return None
        if expires_at.tzinfo is None:
            return None
        return IndexedHospital(
            origin,
            identity,
            expires_at,
            (first, second) if first and second else None,
            section,
            chunks,
        )

    @staticmethod
    def _digest(slug: str, hospital: IndexedHospital) -> str:
        document = hospital.document
        record = (
            slug,
            document.publication_identity().model_dump(mode="json"),
            document.title,
            document.fingerprint.size_bytes,
            hospital.origin,
            hospital.expires_at.isoformat(),
            hospital.visitor_hours,
            hospital.visitor_section,
            [(chunk.heading, chunk.text, chunk.page) for chunk in hospital.chunks],
        )
        return sha256(dumps(record, sort_keys=True).encode()).hexdigest()

    def _is_published(
        self, connection: Connection, slug: str, hospital: IndexedHospital
    ) -> bool:
        row = connection.execute(
            "SELECT intake_digest FROM hospital_publication "
            "WHERE slug = ? AND published = 1",
            (slug,),
        ).fetchone()
        return (
            row is not None
            and hospital.expires_at > datetime.now(UTC)
            and row[0] == self._digest(slug, hospital)
        )

    def publish(self, slug: str, approval: PublicationIdentity) -> bool:
        with closing(self._connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            hospital = self._read(connection, slug)
            if (
                hospital is None
                or hospital.expires_at <= datetime.now(UTC)
                or hospital.document.publication_identity() != approval
            ):
                return False
            result = connection.execute(
                """UPDATE hospital_publication SET published = 1
                   WHERE slug = ? AND intake_digest = ?""",
                (slug, self._digest(slug, hospital)),
            )
            return result.rowcount == 1

    def _mark_pending(
        self, connection: Connection, slug: str, hospital: IndexedHospital
    ) -> None:
        connection.execute(
            """INSERT INTO hospital_publication VALUES (?, ?, 0)
               ON CONFLICT(slug) DO UPDATE
               SET intake_digest = excluded.intake_digest, published = 0""",
            (slug, self._digest(slug, hospital)),
        )

    @staticmethod
    def _store_chunks(
        connection: Connection, slug: str, hospital: IndexedHospital
    ) -> None:
        connection.executemany(
            """INSERT INTO hospital_chunks VALUES (?, ?, ?, ?, ?, ?)""",
            [
                (
                    slug,
                    str(hospital.document.version_id),
                    i,
                    chunk.heading,
                    chunk.text,
                    chunk.page,
                )
                for i, chunk in enumerate(hospital.chunks, start=1)
            ],
        )

    def add(self, slug: str, hospital: IndexedHospital) -> bool:
        document = hospital.document
        with closing(self._connect()) as connection, connection:
            result = connection.execute(
                """INSERT OR IGNORE INTO hospitals
                   SELECT ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                   WHERE (SELECT COUNT(*) FROM hospitals) < ?""",
                (
                    slug,
                    hospital.origin,
                    hospital.expires_at.isoformat(),
                    *(hospital.visitor_hours or ("", "")),
                    document.title,
                    hospital.visitor_section,
                    str(document.source_id),
                    str(document.document_id),
                    str(document.version_id),
                    document.fingerprint.sha256,
                    document.fingerprint.size_bytes,
                    _MAX_HOSPITALS,
                ),
            )
            if result.rowcount != 1:
                return False
            self._store_chunks(connection, slug, hospital)
            self._mark_pending(connection, slug, hospital)
            return True

    def replace(
        self, slug: str, previous: IndexedHospital, replacement: IndexedHospital
    ) -> bool:
        document = replacement.document
        with closing(self._connect()) as connection, connection:
            result = connection.execute(
                """UPDATE hospitals
                   SET expires = ?, first_window = ?, second_window = ?,
                       title = ?, section = ?, version = ?, sha = ?, size = ?
                   WHERE slug = ? AND expires = ?""",
                (
                    replacement.expires_at.isoformat(),
                    *(replacement.visitor_hours or ("", "")),
                    document.title,
                    replacement.visitor_section,
                    str(document.version_id),
                    document.fingerprint.sha256,
                    document.fingerprint.size_bytes,
                    slug,
                    previous.expires_at.isoformat(),
                ),
            )
            if result.rowcount != 1:
                return False
            connection.execute("DELETE FROM hospital_chunks WHERE slug = ?", (slug,))
            self._store_chunks(connection, slug, replacement)
            self._mark_pending(connection, slug, replacement)
            return True


class _FaqParagraphs(HTMLParser):
    """Read direct paragraph text without rendering or fetching HTML."""

    def __init__(self) -> None:
        super().__init__()
        self.lines: list[str] = []
        self._paragraph: list[str] | None = None
        self._ignored: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self._ignored:
            return
        if tag in {"head", "script", "style", "template"}:
            self._ignored = tag
        elif tag == "p":
            self._paragraph = []

    def handle_data(self, data: str) -> None:
        if self._paragraph is not None and self._ignored is None:
            self._paragraph.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self._ignored:
            if tag == self._ignored:
                self._ignored = None
        elif tag == "p" and self._paragraph is not None:
            self.lines.append("".join(self._paragraph))
            self._paragraph = None


def index_hospital(
    slug: str,
    hospital_name: str,
    title: str,
    origin: str,
    data: bytes,
    document_format: DocumentFormat,
    scanned_runtime: ScannedUploadRuntime | None = None,
) -> IndexedHospital | None:
    now = datetime.now(UTC)
    expires = now + timedelta(seconds=_LIFETIME)
    tenant = uuid5(NAMESPACE_URL, f"medinexus-demo-hospital:{slug}")
    scope = TenantScope(tenant_id=tenant, facility_id=uuid5(tenant, "facility"))
    classification = DataClassification.SYNTHETIC
    source = SourceRecord(
        source_id=uuid5(tenant, "source"),
        scope=scope,
        source_type=SourceType.SYNTHETIC,
        classification=classification,
        display_name=hospital_name,
        review_owner_id=uuid5(tenant, "reviewer"),
        freshness_policy=_POLICY,
    )
    document = DocumentRecord(
        document_id=uuid5(tenant, "visitor-document"),
        source_id=source.source_id,
        scope=scope,
        title=title,
        document_format=document_format,
        classification=classification,
    )
    fingerprint = ContentFingerprint(
        sha256=sha256(data).hexdigest(), size_bytes=len(data)
    )
    version = DocumentVersion(
        version_id=uuid5(document.document_id, fingerprint.sha256),
        document_id=document.document_id,
        source_id=source.source_id,
        scope=scope,
        version_number=1,
        classification=classification,
        content_fingerprint=fingerprint,
        acquired_at=now,
    )
    grant = SourceAuthorization(
        authorization_id=uuid5(tenant, "grant"),
        source_id=source.source_id,
        scope=scope,
        status=AuthorizationStatus.APPROVED,
        permissions=frozenset({PermissionScope.EXTRACTION, PermissionScope.DISPLAY}),
        authority_reference="local-synthetic-demo",
        evidence_reference="local-synthetic-demo-faq",
        granted_at=now,
        reviewed_at=now,
        expires_at=expires,
    )
    candidates: list[tuple[str, int | None]]
    if document_format is DocumentFormat.PDF:
        extracted = extract_native_pdf(
            data,
            source=source,
            authorization=grant,
            document=document,
            version=version,
            trusted_scope=scope,
            evaluation_time=now,
            limits=_LIMITS,
            deadline_seconds=5.0,
        )
        if extracted is PdfExtractionFailure.OCR_REQUIRED and scanned_runtime:
            scanned = extract_scanned_pdf_ocr(
                data,
                source=source,
                authorization=grant,
                document=document,
                version=version,
                trusted_scope=scope,
                evaluation_time=now,
                limits=_LIMITS,
                rasterizer=scanned_runtime.rasterizer,
                ocr_runtime=scanned_runtime.recognizer,
                deadline_seconds=25.0,
            )
            if isinstance(scanned, ScannedPdfOcrFailure):
                return None
            pages = scanned.pages
        elif isinstance(extracted, PdfExtractionFailure):
            return None
        else:
            pages = extracted.pages
        candidates = [
            (line, page.page_number)
            for page in pages
            for line in page.text.splitlines()
        ]
    else:
        checked = _validate_extraction_input(
            data,
            source=source,
            authorization=grant,
            document=document,
            version=version,
            trusted_scope=scope,
            evaluation_time=now,
            limits=_LIMITS,
            document_format=document_format,
        )
        if isinstance(checked, PdfExtractionFailure):
            return None
        text = data.decode("utf-8")
        if document_format is DocumentFormat.HTML:
            parser = _FaqParagraphs()
            parser.feed(text)
            parser.close()
            candidates = [(line, None) for line in parser.lines]
        else:
            candidates = [(line, None) for line in text.splitlines()]
    matches = [
        (windows, page)
        for line, page in candidates
        if (windows := parse_visiting_hours(line)) is not None
    ]
    chunks = build_chunks(candidates)
    if len(matches) > 1 or not chunks:
        return None
    windows, page = matches[0] if matches else (None, None)
    section = f"Visiting hours · Page {page}" if page is not None else "Visiting hours"
    return IndexedHospital(
        origin,
        IndexedDocument(
            document.title,
            source.source_id,
            document.document_id,
            version.version_id,
            fingerprint,
        ),
        expires,
        windows,
        section,
        chunks,
    )
