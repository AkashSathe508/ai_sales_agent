"""Knowledge Base REST router (folders, multi-file upload, zip import, chunks, reindex)."""

from __future__ import annotations

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from pydantic import BaseModel, Field

from app.auth.deps import AuthUser, get_current_user, require_role
from app.knowledge.service import PayloadTooLargeError, knowledge_service
from app.rag.ingestion.loader import UnsupportedFileError

router = APIRouter(prefix="/api/v1/knowledge", tags=["Knowledge Base"])


class FolderCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=256)
    parent_id: str | None = None


class FolderRenameRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=256)


class DocumentMoveRequest(BaseModel):
    folder_id: str = Field(..., min_length=1, max_length=64)


@router.get("/tree")
def get_knowledge_tree(current_user: AuthUser = Depends(get_current_user)):
    folders = knowledge_service.get_tree(current_user.organization_id, current_user.user_id)
    return {"folders": folders, "total_folders": len(folders)}


@router.post("/folders", status_code=status.HTTP_201_CREATED)
def create_folder(
    payload: FolderCreateRequest,
    current_user: AuthUser = Depends(get_current_user),
):
    try:
        folder = knowledge_service.create_or_get_folder(
            organization_id=current_user.organization_id,
            name=payload.name,
            parent_id=payload.parent_id,
            user_id=current_user.user_id,
        )
        return {"folder": folder}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch("/folders/{folder_id}")
def rename_folder(
    folder_id: str,
    payload: FolderRenameRequest,
    current_user: AuthUser = Depends(get_current_user),
):
    try:
        folder = knowledge_service.rename_folder(
            current_user.organization_id, folder_id, payload.name
        )
        return {"folder": folder}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.delete("/folders/{folder_id}")
def delete_folder(
    folder_id: str,
    confirm: bool = Query(default=False),
    current_user: AuthUser = Depends(require_role("admin", "manager")),
):
    if not confirm:
        raise HTTPException(
            status_code=400, detail="Pass confirm=true to delete folder and its documents"
        )
    try:
        knowledge_service.delete_folder(current_user.organization_id, folder_id)
        return {"status": "deleted"}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/documents/upload", status_code=status.HTTP_201_CREATED)
async def upload_documents(
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
    folder_id: str | None = Form(default=None),
    folder_name: str | None = Form(default=None),
    current_user: AuthUser = Depends(get_current_user),
):
    if not files:
        raise HTTPException(status_code=400, detail="At least one file is required")

    created: list[dict] = []
    for upload in files:
        raw = await upload.read()
        try:
            doc = knowledge_service.save_uploaded_document(
                organization_id=current_user.organization_id,
                user_id=current_user.user_id,
                filename=upload.filename or "document.txt",
                raw_bytes=raw,
                folder_id=folder_id,
                folder_name=folder_name,
            )
            background_tasks.add_task(
                knowledge_service.ingest_document, doc["id"], current_user.organization_id
            )
            created.append(doc)
        except PayloadTooLargeError as exc:
            raise HTTPException(status_code=413, detail=str(exc)) from exc
        except UnsupportedFileError as exc:
            raise HTTPException(status_code=415, detail=str(exc)) from exc
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"documents": created, "total": len(created)}


@router.post("/import-zip", status_code=status.HTTP_201_CREATED)
async def import_zip(
    file: UploadFile = File(...),
    current_user: AuthUser = Depends(get_current_user),
):
    raw = await file.read()
    try:
        docs = knowledge_service.import_zip(
            organization_id=current_user.organization_id,
            user_id=current_user.user_id,
            zip_bytes=raw,
        )
        return {"documents": docs, "total": len(docs)}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid zip archive: {exc}") from exc


@router.get("/documents/{doc_id}")
def get_document(doc_id: str, current_user: AuthUser = Depends(get_current_user)):
    doc = knowledge_service.get_document(current_user.organization_id, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


@router.get("/documents/{doc_id}/content")
def get_document_content(doc_id: str, current_user: AuthUser = Depends(get_current_user)):
    try:
        return knowledge_service.get_document_content(current_user.organization_id, doc_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/documents/{doc_id}/chunks")
def get_document_chunks(doc_id: str, current_user: AuthUser = Depends(get_current_user)):
    try:
        chunks = knowledge_service.get_document_chunks(current_user.organization_id, doc_id)
        return {"document_id": doc_id, "chunks": chunks, "total": len(chunks)}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/documents/{doc_id}/download")
def download_document(doc_id: str, current_user: AuthUser = Depends(get_current_user)):
    try:
        filename, mime, raw = knowledge_service.get_document_download(
            current_user.organization_id, doc_id
        )
        return Response(
            content=raw,
            media_type=mime,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/documents/{doc_id}/reindex")
def reindex_document(
    doc_id: str,
    background_tasks: BackgroundTasks,
    current_user: AuthUser = Depends(get_current_user),
):
    doc = knowledge_service.get_document(current_user.organization_id, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    background_tasks.add_task(
        knowledge_service.ingest_document, doc_id, current_user.organization_id
    )
    return {"status": "reindexing", "document_id": doc_id}


@router.patch("/documents/{doc_id}")
def move_document(
    doc_id: str,
    payload: DocumentMoveRequest,
    current_user: AuthUser = Depends(get_current_user),
):
    try:
        doc = knowledge_service.move_document(
            current_user.organization_id, doc_id, payload.folder_id
        )
        return {"document": doc}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/documents/{doc_id}")
def delete_document(
    doc_id: str,
    current_user: AuthUser = Depends(require_role("admin", "manager")),
):
    try:
        knowledge_service.delete_document(current_user.organization_id, doc_id)
        return {"status": "deleted"}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
