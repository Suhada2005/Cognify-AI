import pymupdf as fitz
from typing import Tuple, List
from backend.app.config import settings
from backend.app.schemas.document import ExtractedPage, DocumentMetadata
from backend.app.services.ocr_service import ocr_pdf_page


class PDFProcessingError(Exception):
    """Custom exception raised for PDF validation and extraction errors."""
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def validate_pdf_content(file_bytes: bytes, filename: str) -> None:
    """
    Validate binary content for format, magic bytes, and optional configured size limits.
    No application-level size limit is enforced by default (unlimited).
    """
    # 1. Check if empty
    if not file_bytes or len(file_bytes) == 0:
        raise PDFProcessingError(
            message=f"Uploaded file '{filename}' is empty (0 bytes).",
            status_code=400,
        )

    # 2. Check maximum file size ONLY if an optional limit is explicitly configured
    if settings.max_upload_size_bytes is not None and len(file_bytes) > settings.max_upload_size_bytes:
        raise PDFProcessingError(
            message=(
                f"File '{filename}' exceeds maximum configured upload limit of "
                f"{settings.MAX_UPLOAD_SIZE_MB} MB."
            ),
            status_code=413,
        )

    # 3. Check PDF magic bytes (%PDF-)
    # A valid PDF must begin with '%PDF-' within the first 1024 bytes (typically index 0)
    header_snippet = file_bytes[:1024]
    if b"%PDF-" not in header_snippet:
        raise PDFProcessingError(
            message=(
                f"File '{filename}' does not contain a valid PDF signature ('%PDF-'). "
                "The file may be corrupted, renamed, or in an unsupported format."
            ),
            status_code=400,
        )


def _process_fitz_doc(
    doc,
    original_filename: str,
    run_ocr: bool = True,
) -> Tuple[DocumentMetadata, List[ExtractedPage], bool, bool, str | None, List[int]]:
    try:
        # Check for encrypted or password protected PDFs
        if doc.is_encrypted:
            raise PDFProcessingError(
                message=(
                    f"Document '{original_filename}' is encrypted or password-protected. "
                    "Please upload an unencrypted document."
                ),
                status_code=422,
            )

        page_count = doc.page_count
        if page_count == 0:
            raise PDFProcessingError(
                message=f"Document '{original_filename}' has 0 pages.",
                status_code=422,
            )

        # Extract document metadata
        meta_dict = doc.metadata or {}
        metadata = DocumentMetadata(
            title=meta_dict.get("title") or None,
            author=meta_dict.get("author") or None,
            subject=meta_dict.get("subject") or None,
            creator=meta_dict.get("creator") or None,
            producer=meta_dict.get("producer") or None,
            creation_date=meta_dict.get("creationDate") or None,
        )

        extracted_pages: List[ExtractedPage] = []
        total_chars = 0
        total_images = 0
        ocr_pages_count = 0
        scanned_page_indices: List[int] = []

        # Extract page-by-page text (with optional per-page OCR fallback)
        for page_idx in range(page_count):
            page = doc.load_page(page_idx)
            raw_text = page.get_text("text") or ""
            cleaned_text = raw_text.strip()

            images = page.get_images()
            has_images = len(images) > 0
            if has_images:
                total_images += len(images)

            if len(cleaned_text) < 20 and has_images:
                scanned_page_indices.append(page_idx)
                if run_ocr:
                    ocr_text = ocr_pdf_page(page)
                    if ocr_text:
                        cleaned_text = f"{cleaned_text}\n{ocr_text}".strip() if cleaned_text else ocr_text
                        ocr_pages_count += 1

            char_count = len(cleaned_text)
            words = cleaned_text.split()
            word_count = len(words)
            total_chars += char_count

            extracted_pages.append(
                ExtractedPage(
                    page_number=page_idx + 1,
                    text=cleaned_text,
                    char_count=char_count,
                    word_count=word_count,
                    has_images=has_images,
                )
            )

        is_scanned = False
        ocr_recommended = False
        ocr_note = None

        if ocr_pages_count > 0:
            is_scanned = True
            ocr_recommended = False
            ocr_note = (
                f"Scanned PDF processed: OCR automatically extracted text from {ocr_pages_count} "
                f"page(s) using RapidOCR."
            )
        else:
            avg_chars_per_page = total_chars / page_count if page_count > 0 else 0
            if scanned_page_indices or total_chars < 50 or (avg_chars_per_page < 30 and total_images > 0):
                is_scanned = True
                ocr_recommended = True
                ocr_note = (
                    "Scanned or image-only PDF detected: This document has minimal or no "
                    "extractable selectable text."
                )

        return metadata, extracted_pages, is_scanned, ocr_recommended, ocr_note, scanned_page_indices
    finally:
        doc.close()


def extract_pdf_data(file_bytes: bytes, original_filename: str) -> Tuple[DocumentMetadata, List[ExtractedPage], bool, bool, str | None]:
    """
    Parse the PDF document from memory bytes with PyMuPDF.
    """
    validate_pdf_content(file_bytes, original_filename)
    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as e:
        raise PDFProcessingError(
            message=f"Failed to open PDF document. File is corrupted or unreadable: {str(e)}",
            status_code=400,
        )
    meta, pages, is_scanned, ocr_rec, ocr_note, _ = _process_fitz_doc(doc, original_filename, run_ocr=True)
    return meta, pages, is_scanned, ocr_rec, ocr_note


def extract_pdf_data_from_path(file_path: str, original_filename: str) -> Tuple[DocumentMetadata, List[ExtractedPage], bool, bool, str | None]:
    """
    Parse a streamed PDF document directly from disk with PyMuPDF (runs synchronous OCR).
    """
    try:
        doc = fitz.open(file_path)
    except Exception as e:
        raise PDFProcessingError(
            message=f"Failed to open PDF document. File is corrupted or unreadable: {str(e)}",
            status_code=400,
        )
    meta, pages, is_scanned, ocr_rec, ocr_note, _ = _process_fitz_doc(doc, original_filename, run_ocr=True)
    return meta, pages, is_scanned, ocr_rec, ocr_note


def extract_selectable_text_from_path(
    file_path: str,
    original_filename: str,
) -> Tuple[DocumentMetadata, List[ExtractedPage], bool, bool, str | None, List[int]]:
    """
    Fast Stage-1 extraction: parses metadata and selectable text only (< 0.5s),
    returning scanned_page_indices so OCR can run asynchronously in the background.
    """
    try:
        doc = fitz.open(file_path)
    except Exception as e:
        raise PDFProcessingError(
            message=f"Failed to open PDF document. File is corrupted or unreadable: {str(e)}",
            status_code=400,
        )
    return _process_fitz_doc(doc, original_filename, run_ocr=False)
