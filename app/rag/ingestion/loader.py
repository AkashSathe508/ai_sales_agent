"""Document loaders and validators for RAG ingestion (.md, .txt, .pdf, .docx, .csv, .json)."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any

ALLOWED_EXTENSIONS: dict[str, str] = {
    ".md": "text/markdown",
    ".txt": "text/plain",
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".csv": "text/csv",
    ".json": "application/json",
}


class UnsupportedFileError(ValueError):
    """Raised when extension or magic bytes do not match an allowed format."""


def detect_and_validate_file(filename: str, content: bytes) -> tuple[str, str]:
    """Validate extension and inspect magic bytes/payload. Returns (ext, canonical_mime)."""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise UnsupportedFileError(
            f"Unsupported file extension '{ext or 'none'}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
        )

    if ext == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise UnsupportedFileError("File extension is .pdf but magic bytes do not match PDF")
    elif ext == ".docx":
        if not content.startswith(b"PK\x03\x04"):
            raise UnsupportedFileError(
                "File extension is .docx but magic bytes do not match DOCX/ZIP"
            )
    else:
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise UnsupportedFileError(f"Text file '{filename}' must be UTF-8 encoded") from exc
        if ext == ".json":
            try:
                json.loads(text)
            except json.JSONDecodeError as exc:
                raise UnsupportedFileError(f"Invalid JSON file '{filename}': {exc}") from exc

    return ext, ALLOWED_EXTENSIONS[ext]


def extract_text_from_bytes(filename: str, content: bytes) -> str:
    """Extract clean text from supported document formats."""
    ext, _ = detect_and_validate_file(filename, content)

    if ext in {".md", ".txt"}:
        return content.decode("utf-8")

    if ext == ".json":
        data = json.loads(content.decode("utf-8"))
        return json.dumps(data, indent=2, ensure_ascii=False)

    if ext == ".csv":
        text = content.decode("utf-8")
        reader = csv.reader(io.StringIO(text))
        rows = [" | ".join(cell.strip() for cell in row) for row in reader if any(row)]
        return "\n".join(rows)

    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(content))
        pages = []
        for idx, page in enumerate(reader.pages, start=1):
            extracted = (page.extract_text() or "").strip()
            if extracted:
                pages.append(f"## Page {idx}\n\n{extracted}")
        return "\n\n".join(pages)

    if ext == ".docx":
        import docx

        doc = docx.Document(io.BytesIO(content))
        parts = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    parts.append(row_text)
        return "\n\n".join(parts)

    raise UnsupportedFileError(f"Unsupported extension: {ext}")


class LoadedDocument:
    """Represents a raw document loaded into memory."""

    def __init__(
        self,
        document_id: str,
        title: str,
        content: str,
        source: str,
        doc_type: str = "markdown",
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self.document_id = document_id
        self.title = title
        self.content = content
        self.source = source
        self.doc_type = doc_type
        self.metadata = metadata or {}


class DocumentLoader:
    """Loads documents from files or directories."""

    @staticmethod
    def load_file(file_path: str | Path) -> LoadedDocument:
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"Document file not found: {file_path}")

        content = extract_text_from_bytes(path.name, path.read_bytes())
        stem = path.stem.replace("_", " ").title()
        doc_id = f"doc_{path.stem}"

        return LoadedDocument(
            document_id=doc_id,
            title=stem,
            content=content,
            source=str(path),
            doc_type=path.suffix.lstrip("."),
            metadata={"file_name": path.name},
        )

    @staticmethod
    def load_directory(dir_path: str | Path) -> list[LoadedDocument]:
        path = Path(dir_path)
        if not path.is_dir():
            return []

        docs = []
        for ext in ("*.md", "*.txt", "*.pdf", "*.docx", "*.csv", "*.json"):
            for f in sorted(path.glob(ext)):
                docs.append(DocumentLoader.load_file(f))
        return docs
