import uuid
import asyncio
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, BackgroundTasks, UploadFile, File, HTTPException, Query, status, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.config import settings
from backend.app.db.session import get_db
from backend.app.models.user import User
from backend.app.models.document import Document
from backend.app.core.security import get_optional_user
from backend.app.schemas.document import DocumentUploadResponse, ExtractedPage, DocumentMetadata
from backend.app.schemas.ai import DocumentSummaryResponse, StudyNotesResponse
from backend.app.services.storage_service import (
    sanitize_filename,
    generate_safe_storage_name,
    format_file_size,
    save_uploaded_file,
    save_document_json,
    load_document_json,
    get_stored_pdf_path,
    delete_document_files,
)
from backend.app.services.pdf_service import (
    extract_pdf_data,
    extract_pdf_data_from_path,
    extract_selectable_text_from_path,
    PDFProcessingError,
)
from backend.app.services.ocr_service import process_background_ocr_async
from backend.app.services.ai.factory import get_llm_service
from backend.app.services.ai.exceptions import (
    AIConfigurationError,
    AIRateLimitError,
    AITimeoutError,
    AIServiceError,
)

router = APIRouter(prefix="/api/documents", tags=["Documents"])


async def _verify_document_ownership(
    document_id: str,
    current_user: Optional[User],
    db: AsyncSession,
) -> None:
    """
    Enforces document isolation:
    - If document has user_id (private document), access is restricted strictly to that owner.
    - If document has user_id=None (guest/legacy demo document), anyone can view it.
    """
    try:
        stmt = select(Document).where(Document.id == document_id)
        res = await db.execute(stmt)
        doc_record = res.scalar_one_or_none()
        if doc_record and doc_record.user_id is not None:
            if not current_user or current_user.id != doc_record.user_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You do not have permission to access this private document.",
                )
    except HTTPException:
        raise
    except Exception:
        # Fall through safely on edge errors
        pass


@router.get(
    "",
    summary="List User Documents",
    description="Lists documents belonging to the authenticated user, or guest documents if unauthenticated.",
)
async def list_documents(
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        if current_user:
            stmt = select(Document).where(Document.user_id == current_user.id).order_by(Document.created_at.desc())
        else:
            stmt = select(Document).where(Document.user_id == None).order_by(Document.created_at.desc())
        res = await db.execute(stmt)
        docs = res.scalars().all()
        return [
            {
                "id": d.id,
                "original_filename": d.original_filename,
                "stored_filename": d.stored_filename,
                "file_size_bytes": d.file_size_bytes,
                "page_count": d.page_count,
                "total_words": d.total_words,
                "total_characters": d.total_characters,
                "is_scanned": d.is_scanned,
                "created_at": d.created_at.isoformat() if d.created_at else None,
            }
            for d in docs
        ]
    except Exception:
        return []


@router.post(
    "",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload & Extract PDF Document",
    description=(
        "Accepts a PDF upload, verifies file format and magic bytes, extracts text page-by-page "
        "using PyMuPDF, detects scanned/image-only documents, and securely stores the file."
    ),
)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(..., description="PDF document file (.pdf)"),
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is missing from upload request.",
        )

    clean_filename = sanitize_filename(file.filename)
    if not clean_filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Unsupported file type for '{file.filename}'. "
                "Only standard PDF documents (.pdf) are supported."
            ),
        )

    # If an optional upload limit is explicitly configured, check size before reading
    if (
        settings.max_upload_size_bytes is not None
        and file.size is not None
        and file.size > settings.max_upload_size_bytes
    ):
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=(
                f"File '{file.filename}' exceeds maximum configured upload limit of "
                f"{settings.MAX_UPLOAD_SIZE_MB} MB."
            ),
        )

    doc_id = str(uuid.uuid4())
    stored_name = f"{doc_id}.pdf"
    dest_path = settings.storage_path / stored_name
    total_bytes = 0
    chunk_size = 1024 * 1024  # 1 MB streaming chunks
    first_chunk_checked = False

    try:
        with open(dest_path, "wb") as out_f:
            while True:
                chunk = await file.read(chunk_size)
                if not chunk:
                    break
                if not first_chunk_checked:
                    first_chunk_checked = True
                    if b"%PDF-" not in chunk[:1024]:
                        raise PDFProcessingError(
                            message=(
                                f"File '{clean_filename}' does not contain a valid PDF signature ('%PDF-'). "
                                "The file may be corrupted, renamed, or in an unsupported format."
                            ),
                            status_code=400,
                        )
                total_bytes += len(chunk)
                if settings.max_upload_size_bytes is not None and total_bytes > settings.max_upload_size_bytes:
                    raise PDFProcessingError(
                        message=(
                            f"File '{clean_filename}' exceeds maximum configured upload limit of "
                            f"{settings.MAX_UPLOAD_SIZE_MB} MB."
                        ),
                        status_code=413,
                    )
                out_f.write(chunk)

        if total_bytes == 0:
            raise PDFProcessingError(
                message=f"Uploaded file '{clean_filename}' is empty (0 bytes).",
                status_code=400,
            )

        (
            metadata,
            pages,
            is_scanned,
            ocr_recommended,
            ocr_note,
            scanned_page_indices,
        ) = await asyncio.to_thread(extract_selectable_text_from_path, str(dest_path), clean_filename)
    except PDFProcessingError as pe:
        if dest_path.exists():
            dest_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=pe.status_code,
            detail=pe.message,
        )
    except Exception as e:
        if dest_path.exists():
            dest_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error while processing PDF: {str(e)}",
        )

    total_characters = sum(p.char_count for p in pages)
    total_words = sum(p.word_count for p in pages)

    has_ocr_work = len(scanned_page_indices) > 0
    ocr_status = "pending" if has_ocr_work else "completed"
    ocr_pages_total = len(scanned_page_indices)
    if has_ocr_work:
        ocr_note = (
            f"Scanned PDF uploaded. Running OCR in background for {ocr_pages_total} page(s)..."
        )

    response = DocumentUploadResponse(
        id=doc_id,
        original_filename=clean_filename,
        stored_filename=stored_name,
        file_size_bytes=total_bytes,
        file_size_formatted=format_file_size(total_bytes),
        page_count=len(pages),
        total_characters=total_characters,
        total_words=total_words,
        is_scanned=is_scanned,
        ocr_recommended=ocr_recommended,
        ocr_note=ocr_note,
        ocr_status=ocr_status,
        ocr_pages_done=0,
        ocr_pages_total=ocr_pages_total,
        ocr_error=None,
        metadata=metadata,
        pages=pages,
        uploaded_at=datetime.now(timezone.utc),
    )

    # Persist extracted JSON record for subsequent AI operations and background OCR polling
    save_document_json(doc_id, "", response.model_dump(mode="json"))

    # Persist ownership record in database
    try:
        db_doc = Document(
            id=doc_id,
            user_id=current_user.id if current_user else None,
            original_filename=clean_filename,
            stored_filename=stored_name,
            file_size_bytes=total_bytes,
            page_count=len(pages),
            total_words=total_words,
            total_characters=total_characters,
            is_scanned=is_scanned,
        )
        db.add(db_doc)
        await db.flush()
    except Exception:
        # Fall through safely on edge errors
        pass

    if has_ocr_work:
        background_tasks.add_task(
            process_background_ocr_async,
            doc_id,
            str(dest_path),
            scanned_page_indices,
        )

    return response


@router.get(
    "/{document_id}",
    response_model=DocumentUploadResponse,
    summary="Get Extracted Document Data",
    description="Retrieve document metadata and page-by-page text for a previously uploaded document ID.",
)
async def get_document(
    document_id: str,
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    await _verify_document_ownership(document_id, current_user, db)
    data = load_document_json(document_id, "")
    if not data:
        # Check if PDF file exists and can be re-extracted
        pdf_path = get_stored_pdf_path(document_id)
        if not pdf_path:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document with ID '{document_id}' was not found in storage.",
            )
        # Re-extract
        with open(pdf_path, "rb") as f:
            pdf_bytes = f.read()
        metadata, pages, is_scanned, ocr_rec, ocr_note = extract_pdf_data(pdf_bytes, f"{document_id}.pdf")
        doc_resp = DocumentUploadResponse(
            id=document_id,
            original_filename=f"{document_id}.pdf",
            stored_filename=f"{document_id}.pdf",
            file_size_bytes=len(pdf_bytes),
            file_size_formatted=format_file_size(len(pdf_bytes)),
            page_count=len(pages),
            total_characters=sum(p.char_count for p in pages),
            total_words=sum(p.word_count for p in pages),
            is_scanned=is_scanned,
            ocr_recommended=ocr_rec,
            ocr_note=ocr_note,
            metadata=metadata,
            pages=pages,
            uploaded_at=datetime.now(timezone.utc),
        )
        save_document_json(document_id, "", doc_resp.model_dump(mode="json"))
        return doc_resp

    return DocumentUploadResponse(**data)


def _load_or_reconstruct_pages(document_id: str) -> tuple[str, List[ExtractedPage]]:
    """Helper to load extracted pages and document title for AI processing."""
    data = load_document_json(document_id, "")
    if data:
        pages = [ExtractedPage(**p) for p in data.get("pages", [])]
        title = data.get("metadata", {}).get("title") or data.get("original_filename", "Study Document")
        return title, pages

    pdf_path = get_stored_pdf_path(document_id)
    if not pdf_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document with ID '{document_id}' not found. Please upload the PDF first.",
        )

    with open(pdf_path, "rb") as f:
        pdf_bytes = f.read()
    metadata, pages, _, _, _ = extract_pdf_data(pdf_bytes, f"{document_id}.pdf")
    title = metadata.title or f"{document_id}.pdf"
    return title, pages


def _ensure_extractable_text(document_id: str, pages: List[ExtractedPage], action_label: str) -> None:
    total_chars = sum(p.char_count for p in pages)
    if total_chars > 0:
        return
    doc_json = load_document_json(document_id, "")
    if doc_json:
        ocr_status = doc_json.get("ocr_status")
        if ocr_status in ("pending", "processing"):
            done = doc_json.get("ocr_pages_done", 0)
            total = doc_json.get("ocr_pages_total", 0)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"OCR is still running ({done}/{total} pages processed). Please wait until OCR completes before generating {action_label}.",
            )
        if ocr_status == "failed":
            err = doc_json.get("ocr_error") or "Unknown OCR error"
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot generate {action_label}: OCR failed ({err}).",
            )
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Cannot generate {action_label}: document has no extractable text.",
    )


@router.post(
    "/{document_id}/summary",
    response_model=DocumentSummaryResponse,
    summary="Generate AI Document Summary",
    description=(
        "Synthesizes an academic summary with main topic, executive overview, important concepts, "
        "key points with page citations, definitions, and conclusions using configured LLM."
    ),
)
async def generate_summary(
    document_id: str,
    force_refresh: bool = Query(False, description="Whether to bypass cached summary"),
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    await _verify_document_ownership(document_id, current_user, db)
    # Check cache unless force_refresh is requested
    if not force_refresh:
        cached = load_document_json(document_id, "summary")
        if cached:
            return DocumentSummaryResponse(**cached)

    doc_title, pages = _load_or_reconstruct_pages(document_id)
    _ensure_extractable_text(document_id, pages, "AI summary")

    try:
        llm = get_llm_service()
        summary = await llm.generate_summary(document_id, doc_title, pages)
    except AIConfigurationError as ce:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "error": "AI_KEY_NOT_CONFIGURED",
                "message": ce.message,
                "provider": ce.provider,
                "env_variable": ce.env_var,
                "setup_guide": f"Add {ce.env_var}=\"your_key\" to backend/.env and restart backend.",
            },
        )
    except AIRateLimitError as re:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=re.message)
    except AITimeoutError as te:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=te.message)
    except AIServiceError as se:
        raise HTTPException(status_code=se.status_code, detail=se.message)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error during AI summary generation: {str(e)}")

    # Persist summary
    save_document_json(document_id, "summary", summary.model_dump(mode="json"))
    return summary


@router.get(
    "/{document_id}/summary",
    response_model=DocumentSummaryResponse,
    summary="Get Cached Document Summary",
    description="Retrieve previously generated document summary if available.",
)
async def get_summary(
    document_id: str,
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    await _verify_document_ownership(document_id, current_user, db)
    cached = load_document_json(document_id, "summary")
    if not cached:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No summary generated yet for document '{document_id}'. Call POST /{document_id}/summary first.",
        )
    return DocumentSummaryResponse(**cached)


@router.post(
    "/{document_id}/notes",
    response_model=StudyNotesResponse,
    summary="Generate AI Study Notes",
    description=(
        "Produces structured, exam-ready study notes with clear headings, bullet points, key takeaways, "
        "and page references grounded strictly in the extracted PDF text."
    ),
)
async def generate_study_notes(
    document_id: str,
    force_refresh: bool = Query(False, description="Whether to bypass cached notes"),
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    await _verify_document_ownership(document_id, current_user, db)
    if not force_refresh:
        cached = load_document_json(document_id, "notes")
        if cached:
            return StudyNotesResponse(**cached)

    doc_title, pages = _load_or_reconstruct_pages(document_id)
    _ensure_extractable_text(document_id, pages, "study notes")

    try:
        llm = get_llm_service()
        notes = await llm.generate_study_notes(document_id, doc_title, pages)
    except AIConfigurationError as ce:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "error": "AI_KEY_NOT_CONFIGURED",
                "message": ce.message,
                "provider": ce.provider,
                "env_variable": ce.env_var,
                "setup_guide": f"Add {ce.env_var}=\"your_key\" to backend/.env and restart backend.",
            },
        )
    except AIRateLimitError as re:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=re.message)
    except AITimeoutError as te:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=te.message)
    except AIServiceError as se:
        raise HTTPException(status_code=se.status_code, detail=se.message)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error during study notes generation: {str(e)}")

    save_document_json(document_id, "notes", notes.model_dump(mode="json"))
    return notes


@router.get(
    "/{document_id}/notes",
    response_model=StudyNotesResponse,
    summary="Get Cached Study Notes",
    description="Retrieve previously generated study notes if available.",
)
async def get_study_notes(
    document_id: str,
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    await _verify_document_ownership(document_id, current_user, db)
    cached = load_document_json(document_id, "notes")
    if not cached:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No study notes generated yet for document '{document_id}'. Call POST /{document_id}/notes first.",
        )
    return StudyNotesResponse(**cached)


@router.delete(
    "/{document_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete Document",
    description="Safely deletes a document, its stored PDF file, and cached AI summaries/notes.",
)
async def delete_document(
    document_id: str,
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    await _verify_document_ownership(document_id, current_user, db)

    stmt = select(Document).where(Document.id == document_id)
    res = await db.execute(stmt)
    doc_record = res.scalar_one_or_none()

    if doc_record:
        if doc_record.user_id is not None and (not current_user or current_user.id != doc_record.user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to delete this private document.",
            )
        await db.delete(doc_record)
        await db.flush()

    delete_document_files(document_id)
    return {"message": f"Document '{document_id}' deleted successfully."}
