"""Tenant-scoped Knowledge Base service with folder tree, background ingestion, and company-scoped RAG retrieval."""

from __future__ import annotations

import hashlib
import io
import math
import re
import uuid
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any

from sqlalchemy import delete, func, select

from app.config.settings import get_settings
from app.database.api_store import get_session_factory
from app.database.models.orm_models import KnowledgeChunk, KnowledgeDocument, KnowledgeFolder
from app.knowledge.lead_extractor import sync_lead_from_document
from app.observability.logging import get_logger
from app.rag.ingestion.chunker import MarkdownSectionChunker
from app.rag.ingestion.loader import (
    UnsupportedFileError,
    detect_and_validate_file,
    extract_text_from_bytes,
)
from app.schemas import Evidence, RetrievalMethod
from app.services.storage import BASE_DIR, get_storage_backend, sanitize_filename, slugify_folder

logger = get_logger(__name__)


class PayloadTooLargeError(ValueError):
    pass


class KnowledgeService:
    def ensure_general_folder_seeded(
        self, organization_id: str, user_id: str | None = None
    ) -> None:
        factory = get_session_factory()
        with factory.begin() as session:
            existing_folder = session.scalar(
                select(KnowledgeFolder.id)
                .where(KnowledgeFolder.organization_id == organization_id)
                .limit(1)
            )
            if existing_folder:
                return
            general = KnowledgeFolder(
                id=f"fld_{uuid.uuid4().hex[:12]}",
                organization_id=organization_id,
                name="General",
                slug="general",
                parent_id=None,
                created_by=user_id,
            )
            session.add(general)
            session.flush()
            general_id = general.id

        # Seed sample_documents into the General folder for this org
        sample_dir = BASE_DIR / "data" / "sample_documents"
        if sample_dir.is_dir():
            for md_file in sorted(sample_dir.glob("*.md")):
                raw_bytes = md_file.read_bytes()
                doc = self.save_uploaded_document(
                    organization_id=organization_id,
                    user_id=user_id,
                    filename=md_file.name,
                    raw_bytes=raw_bytes,
                    folder_id=general_id,
                )
                self.ingest_document(doc["id"], organization_id, sync_lead=False)

    def _folder_dict(self, folder: KnowledgeFolder, docs: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "id": folder.id,
            "name": folder.name,
            "slug": folder.slug,
            "parent_id": folder.parent_id,
            "created_at": folder.created_at.isoformat() if folder.created_at else None,
            "document_count": len(docs),
            "documents": docs,
        }

    def _doc_dict(self, doc: KnowledgeDocument, folder_name: str = "") -> dict[str, Any]:
        return {
            "id": doc.id,
            "folder_id": doc.folder_id,
            "folder_name": folder_name,
            "filename": doc.filename,
            "doc_type": doc.doc_type,
            "mime": doc.mime,
            "size_bytes": doc.size_bytes,
            "sha256": doc.sha256,
            "status": doc.status,
            "error": doc.error,
            "chunk_count": doc.chunk_count,
            "version": doc.version,
            "uploaded_by": doc.uploaded_by,
            "created_at": doc.created_at.isoformat() if doc.created_at else None,
            "updated_at": doc.updated_at.isoformat() if doc.updated_at else None,
        }

    def get_tree(self, organization_id: str, user_id: str | None = None) -> list[dict[str, Any]]:
        self.ensure_general_folder_seeded(organization_id, user_id)
        factory = get_session_factory()
        with factory() as session:
            folders = session.scalars(
                select(KnowledgeFolder)
                .where(KnowledgeFolder.organization_id == organization_id)
                .order_by(KnowledgeFolder.name)
            ).all()
            docs = session.scalars(
                select(KnowledgeDocument)
                .where(KnowledgeDocument.organization_id == organization_id)
                .order_by(KnowledgeDocument.filename, KnowledgeDocument.version.desc())
            ).all()
            folder_names = {f.id: f.name for f in folders}
            docs_by_folder: dict[str, list[dict[str, Any]]] = {f.id: [] for f in folders}
            for doc in docs:
                docs_by_folder.setdefault(doc.folder_id, []).append(
                    self._doc_dict(doc, folder_names.get(doc.folder_id, ""))
                )
            return [self._folder_dict(f, docs_by_folder.get(f.id, [])) for f in folders]

    def create_or_get_folder(
        self,
        *,
        organization_id: str,
        name: str,
        parent_id: str | None = None,
        user_id: str | None = None,
    ) -> dict[str, Any]:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Folder name cannot be empty")
        slug = slugify_folder(clean_name)
        factory = get_session_factory()
        with factory.begin() as session:
            existing = session.scalar(
                select(KnowledgeFolder).where(
                    KnowledgeFolder.organization_id == organization_id,
                    KnowledgeFolder.parent_id == parent_id,
                    KnowledgeFolder.slug == slug,
                )
            )
            if existing:
                return self._folder_dict(existing, [])
            if parent_id:
                parent = session.scalar(
                    select(KnowledgeFolder).where(
                        KnowledgeFolder.id == parent_id,
                        KnowledgeFolder.organization_id == organization_id,
                    )
                )
                if not parent:
                    raise LookupError("Parent folder not found")
            folder = KnowledgeFolder(
                id=f"fld_{uuid.uuid4().hex[:12]}",
                organization_id=organization_id,
                name=clean_name,
                slug=slug,
                parent_id=parent_id,
                created_by=user_id,
            )
            session.add(folder)
            session.flush()
            return self._folder_dict(folder, [])

    def rename_folder(self, organization_id: str, folder_id: str, new_name: str) -> dict[str, Any]:
        clean_name = new_name.strip()
        if not clean_name:
            raise ValueError("Folder name cannot be empty")
        new_slug = slugify_folder(clean_name)
        factory = get_session_factory()
        with factory.begin() as session:
            folder = session.scalar(
                select(KnowledgeFolder).where(
                    KnowledgeFolder.id == folder_id,
                    KnowledgeFolder.organization_id == organization_id,
                )
            )
            if not folder:
                raise LookupError("Folder not found")
            conflict = session.scalar(
                select(KnowledgeFolder).where(
                    KnowledgeFolder.organization_id == organization_id,
                    KnowledgeFolder.parent_id == folder.parent_id,
                    KnowledgeFolder.slug == new_slug,
                    KnowledgeFolder.id != folder_id,
                )
            )
            if conflict:
                raise ValueError(f"A folder named '{clean_name}' already exists")
            folder.name = clean_name
            folder.slug = new_slug
            chunks = session.scalars(
                select(KnowledgeChunk).where(
                    KnowledgeChunk.folder_id == folder_id,
                    KnowledgeChunk.organization_id == organization_id,
                )
            ).all()
            for chunk in chunks:
                chunk.folder_name = clean_name
            session.flush()
            return self._folder_dict(folder, [])

    def delete_folder(self, organization_id: str, folder_id: str) -> None:
        storage = get_storage_backend()
        factory = get_session_factory()
        with factory.begin() as session:
            folder = session.scalar(
                select(KnowledgeFolder).where(
                    KnowledgeFolder.id == folder_id,
                    KnowledgeFolder.organization_id == organization_id,
                )
            )
            if not folder:
                raise LookupError("Folder not found")
            docs = session.scalars(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.folder_id == folder_id,
                    KnowledgeDocument.organization_id == organization_id,
                )
            ).all()
            for doc in docs:
                storage.delete(doc.storage_path)
            session.execute(
                delete(KnowledgeChunk).where(
                    KnowledgeChunk.folder_id == folder_id,
                    KnowledgeChunk.organization_id == organization_id,
                )
            )
            session.execute(
                delete(KnowledgeDocument).where(
                    KnowledgeDocument.folder_id == folder_id,
                    KnowledgeDocument.organization_id == organization_id,
                )
            )
            session.delete(folder)

    def save_uploaded_document(
        self,
        *,
        organization_id: str,
        user_id: str | None,
        filename: str,
        raw_bytes: bytes,
        folder_id: str | None = None,
        folder_name: str | None = None,
    ) -> dict[str, Any]:
        settings = get_settings()
        max_bytes = settings.app.max_upload_size_mb * 1024 * 1024
        if len(raw_bytes) > max_bytes:
            raise PayloadTooLargeError(
                f"File '{filename}' exceeds max upload size of {settings.app.max_upload_size_mb} MB"
            )

        safe_name = sanitize_filename(filename)
        ext, canonical_mime = detect_and_validate_file(safe_name, raw_bytes)
        sha256 = hashlib.sha256(raw_bytes).hexdigest()

        # Resolve target folder
        if folder_id:
            factory = get_session_factory()
            with factory() as session:
                folder = session.scalar(
                    select(KnowledgeFolder).where(
                        KnowledgeFolder.id == folder_id,
                        KnowledgeFolder.organization_id == organization_id,
                    )
                )
                if not folder:
                    raise LookupError("Target folder not found")
                target_folder_id, target_folder_name, target_slug = (
                    folder.id,
                    folder.name,
                    folder.slug,
                )
        else:
            fld = self.create_or_get_folder(
                organization_id=organization_id,
                name=(folder_name or "General"),
                user_id=user_id,
            )
            target_folder_id, target_folder_name, target_slug = fld["id"], fld["name"], fld["slug"]

        factory = get_session_factory()
        with factory.begin() as session:
            # SHA-256 deduplication within same folder & filename
            duplicate = session.scalar(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.organization_id == organization_id,
                    KnowledgeDocument.folder_id == target_folder_id,
                    KnowledgeDocument.filename == safe_name,
                    KnowledgeDocument.sha256 == sha256,
                )
            )
            if duplicate:
                return self._doc_dict(duplicate, target_folder_name)

            max_ver = (
                session.scalar(
                    select(func.max(KnowledgeDocument.version)).where(
                        KnowledgeDocument.organization_id == organization_id,
                        KnowledgeDocument.folder_id == target_folder_id,
                        KnowledgeDocument.filename == safe_name,
                    )
                )
                or 0
            )
            next_ver = max_ver + 1
            rel_key = f"{organization_id}/{target_slug}/v{next_ver}_{safe_name}"
            storage_path = get_storage_backend().save_bytes(rel_key, raw_bytes)

            doc = KnowledgeDocument(
                id=f"kdoc_{uuid.uuid4().hex[:12]}",
                organization_id=organization_id,
                folder_id=target_folder_id,
                filename=safe_name,
                doc_type=ext.lstrip("."),
                mime=canonical_mime,
                size_bytes=len(raw_bytes),
                sha256=sha256,
                storage_path=storage_path,
                status="uploaded",
                chunk_count=0,
                version=next_ver,
                uploaded_by=user_id,
            )
            session.add(doc)
            session.flush()
            return self._doc_dict(doc, target_folder_name)

    def ingest_document(
        self,
        doc_id: str,
        organization_id: str,
        *,
        sync_lead: bool = True,
    ) -> dict[str, Any] | None:
        factory = get_session_factory()
        with factory.begin() as session:
            doc = session.scalar(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.id == doc_id,
                    KnowledgeDocument.organization_id == organization_id,
                )
            )
            if not doc:
                return None
            folder = session.scalar(
                select(KnowledgeFolder).where(KnowledgeFolder.id == doc.folder_id)
            )
            folder_name = folder.name if folder else "General"
            doc.status = "processing"
            doc.error = None
            storage_path = doc.storage_path
            filename = doc.filename
            version = doc.version

        try:
            raw_bytes = get_storage_backend().read_bytes(storage_path)
            text = extract_text_from_bytes(filename, raw_bytes)
            chunker = MarkdownSectionChunker(
                max_chunk_size=get_settings().rag.chunk_size,
                chunk_overlap=get_settings().rag.chunk_overlap,
            )
            chunks = chunker.chunk_document(
                document_id=doc_id,
                document_version_id=f"v{version}",
                source=f"{folder_name}/{filename}",
                title=Path(filename).stem.replace("_", " ").title(),
                text=text,
                base_metadata={"folder": folder_name, "organization_id": organization_id},
            )
            with factory.begin() as session:
                doc = session.scalar(
                    select(KnowledgeDocument).where(
                        KnowledgeDocument.id == doc_id,
                        KnowledgeDocument.organization_id == organization_id,
                    )
                )
                if not doc:
                    return None
                session.execute(
                    delete(KnowledgeChunk).where(
                        KnowledgeChunk.document_id == doc_id,
                        KnowledgeChunk.organization_id == organization_id,
                    )
                )
                for idx, ch in enumerate(chunks):
                    session.add(
                        KnowledgeChunk(
                            id=f"{doc_id}:c{idx}",
                            document_id=doc_id,
                            organization_id=organization_id,
                            folder_id=doc.folder_id,
                            folder_name=folder_name,
                            chunk_index=idx,
                            section=ch.section,
                            content=ch.content,
                            meta_data={
                                "source": f"{folder_name}/{filename}",
                                "title": ch.title,
                                "folder": folder_name,
                            },
                        )
                    )
                doc.status = "indexed"
                doc.chunk_count = len(chunks)
                doc.error = None
                session.flush()
                result_doc = self._doc_dict(doc, folder_name)

            if sync_lead:
                try:
                    sync_lead_from_document(
                        organization_id=organization_id,
                        folder_name=folder_name,
                        filename=filename,
                        text=text,
                        doc_id=doc_id,
                    )
                except Exception as lead_exc:
                    logger.warning(
                        "Lead extraction from knowledge document failed",
                        doc_id=doc_id,
                        error=str(lead_exc),
                    )
            return result_doc
        except Exception as exc:
            logger.error("Knowledge ingestion failed", doc_id=doc_id, error=str(exc))
            with factory.begin() as session:
                doc = session.scalar(
                    select(KnowledgeDocument).where(
                        KnowledgeDocument.id == doc_id,
                        KnowledgeDocument.organization_id == organization_id,
                    )
                )
                if doc:
                    doc.status = "failed"
                    doc.error = str(exc)
                    session.flush()
                    return self._doc_dict(doc, folder_name)
            return None

    def import_zip(
        self,
        *,
        organization_id: str,
        user_id: str | None,
        zip_bytes: bytes,
    ) -> list[dict[str, Any]]:
        imported: list[dict[str, Any]] = []
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                parts = [p for p in info.filename.replace("\\", "/").split("/") if p and p != "."]
                if not parts or any(p == ".." for p in parts):
                    continue
                if len(parts) >= 2:
                    folder_name = parts[-2]
                    filename = parts[-1]
                else:
                    folder_name = "General"
                    filename = parts[0]
                try:
                    raw = zf.read(info)
                    doc = self.save_uploaded_document(
                        organization_id=organization_id,
                        user_id=user_id,
                        filename=filename,
                        raw_bytes=raw,
                        folder_name=folder_name,
                    )
                    self.ingest_document(doc["id"], organization_id, sync_lead=True)
                    refreshed = self.get_document(organization_id, doc["id"])
                    if refreshed:
                        imported.append(refreshed)
                except (UnsupportedFileError, PayloadTooLargeError, ValueError) as exc:
                    logger.warning(
                        "Skipped zip entry during import", entry=info.filename, reason=str(exc)
                    )
        return imported

    def get_document(self, organization_id: str, doc_id: str) -> dict[str, Any] | None:
        factory = get_session_factory()
        with factory() as session:
            doc = session.scalar(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.id == doc_id,
                    KnowledgeDocument.organization_id == organization_id,
                )
            )
            if not doc:
                return None
            folder = session.scalar(
                select(KnowledgeFolder).where(KnowledgeFolder.id == doc.folder_id)
            )
            return self._doc_dict(doc, folder.name if folder else "")

    def get_document_content(self, organization_id: str, doc_id: str) -> dict[str, Any]:
        factory = get_session_factory()
        with factory() as session:
            doc = session.scalar(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.id == doc_id,
                    KnowledgeDocument.organization_id == organization_id,
                )
            )
            if not doc:
                raise LookupError("Document not found")
            raw = get_storage_backend().read_bytes(doc.storage_path)
            text = extract_text_from_bytes(doc.filename, raw)
            return {"id": doc.id, "filename": doc.filename, "content": text}

    def get_document_chunks(self, organization_id: str, doc_id: str) -> list[dict[str, Any]]:
        factory = get_session_factory()
        with factory() as session:
            doc = session.scalar(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.id == doc_id,
                    KnowledgeDocument.organization_id == organization_id,
                )
            )
            if not doc:
                raise LookupError("Document not found")
            rows = session.scalars(
                select(KnowledgeChunk)
                .where(
                    KnowledgeChunk.document_id == doc_id,
                    KnowledgeChunk.organization_id == organization_id,
                )
                .order_by(KnowledgeChunk.chunk_index)
            ).all()
            return [
                {
                    "chunk_id": ch.id,
                    "chunk_index": ch.chunk_index,
                    "section": ch.section,
                    "folder_name": ch.folder_name,
                    "content": ch.content,
                    "char_count": len(ch.content),
                }
                for ch in rows
            ]

    def get_document_download(self, organization_id: str, doc_id: str) -> tuple[str, str, bytes]:
        factory = get_session_factory()
        with factory() as session:
            doc = session.scalar(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.id == doc_id,
                    KnowledgeDocument.organization_id == organization_id,
                )
            )
            if not doc:
                raise LookupError("Document not found")
            raw = get_storage_backend().read_bytes(doc.storage_path)
            return doc.filename, doc.mime, raw

    def move_document(
        self, organization_id: str, doc_id: str, target_folder_id: str
    ) -> dict[str, Any]:
        factory = get_session_factory()
        with factory.begin() as session:
            doc = session.scalar(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.id == doc_id,
                    KnowledgeDocument.organization_id == organization_id,
                )
            )
            if not doc:
                raise LookupError("Document not found")
            folder = session.scalar(
                select(KnowledgeFolder).where(
                    KnowledgeFolder.id == target_folder_id,
                    KnowledgeFolder.organization_id == organization_id,
                )
            )
            if not folder:
                raise LookupError("Target folder not found")
            doc.folder_id = folder.id
            chunks = session.scalars(
                select(KnowledgeChunk).where(
                    KnowledgeChunk.document_id == doc_id,
                    KnowledgeChunk.organization_id == organization_id,
                )
            ).all()
            for ch in chunks:
                ch.folder_id = folder.id
                ch.folder_name = folder.name
                meta = dict(ch.meta_data or {})
                meta["folder"] = folder.name
                meta["source"] = f"{folder.name}/{doc.filename}"
                ch.meta_data = meta
            session.flush()
            return self._doc_dict(doc, folder.name)

    def delete_document(self, organization_id: str, doc_id: str) -> None:
        factory = get_session_factory()
        with factory.begin() as session:
            doc = session.scalar(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.id == doc_id,
                    KnowledgeDocument.organization_id == organization_id,
                )
            )
            if not doc:
                raise LookupError("Document not found")
            get_storage_backend().delete(doc.storage_path)
            session.execute(
                delete(KnowledgeChunk).where(
                    KnowledgeChunk.document_id == doc_id,
                    KnowledgeChunk.organization_id == organization_id,
                )
            )
            session.delete(doc)

    def search_org_knowledge(
        self,
        *,
        query: str,
        organization_id: str,
        company_hint: str | None = None,
        limit: int = 5,
    ) -> list[Evidence]:
        """Search tenant-scoped KnowledgeChunk rows, preferring matching company folders first."""
        factory = get_session_factory()
        with factory() as session:
            folders = session.scalars(
                select(KnowledgeFolder).where(KnowledgeFolder.organization_id == organization_id)
            ).all()
            chunks = session.scalars(
                select(KnowledgeChunk).where(KnowledgeChunk.organization_id == organization_id)
            ).all()

        if not chunks:
            return []

        query_lower = query.lower()
        hint_lower = (company_hint or "").lower()
        matched_folder_ids: set[str] = set()
        for fld in folders:
            fname = fld.name.lower()
            if fname == "general":
                continue
            if re.search(rf"\b{re.escape(fname)}\b", query_lower) or (
                hint_lower and re.search(rf"\b{re.escape(fname)}\b", hint_lower)
            ):
                matched_folder_ids.add(fld.id)

        query_tokens = [t for t in re.findall(r"[a-z0-9]{2,}", query_lower)]
        q_counts = Counter(query_tokens)

        scored: list[tuple[bool, float, KnowledgeChunk]] = []
        for ch in chunks:
            text_lower = f"{ch.section or ''} {ch.folder_name} {ch.content}".lower()
            tokens = re.findall(r"[a-z0-9]{2,}", text_lower)
            t_counts = Counter(tokens)
            overlap = sum(min(q_counts[t], t_counts[t]) for t in q_counts)
            norm = math.sqrt(max(1, len(tokens)))
            is_company_match = ch.folder_id in matched_folder_ids
            score = (overlap / norm) + (2.0 if is_company_match else 0.0)
            if overlap > 0 or is_company_match:
                scored.append((is_company_match, score, ch))

        if not scored:
            # Fallback to top chunks in matched folder or general folder
            scored = [
                (
                    ch.folder_id in matched_folder_ids,
                    0.25 if ch.folder_id in matched_folder_ids else 0.1,
                    ch,
                )
                for ch in chunks
            ]

        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
        top = scored[:limit]
        max_score = max((s for _, s, _ in top), default=1.0) or 1.0

        results: list[Evidence] = []
        for _, raw_score, ch in top:
            meta = dict(ch.meta_data or {})
            source = meta.get("source") or f"{ch.folder_name}/{ch.document_id}"
            title = meta.get("title") or ch.section or source
            rel_score = min(0.99, max(0.15, round(raw_score / max_score, 3)))
            results.append(
                Evidence(
                    evidence_id=f"ev_{uuid.uuid4().hex[:8]}",
                    document_id=ch.document_id,
                    chunk_id=ch.id,
                    source=source,
                    title=str(title),
                    content=ch.content,
                    relevance_score=rel_score,
                    retrieval_method=RetrievalMethod.HYBRID,
                    metadata={
                        "folder": ch.folder_name,
                        "section": ch.section,
                        "organization_id": organization_id,
                    },
                )
            )
        return results


knowledge_service = KnowledgeService()
