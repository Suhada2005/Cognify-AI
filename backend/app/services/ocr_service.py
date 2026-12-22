import asyncio
import logging
import threading
from typing import Optional, List, Tuple
import pymupdf as fitz
import numpy as np

from backend.app.services.storage_service import load_document_json, save_document_json

logger = logging.getLogger(__name__)

_ocr_lock = threading.Lock()
_ocr_engine: Optional[object] = None
_ocr_init_failed: bool = False

_jobs_lock = threading.Lock()
_active_ocr_jobs: set[str] = set()
_shutdown_event = threading.Event()


def signal_ocr_shutdown() -> None:
    """Signals any active background OCR loops to stop cleanly on server shutdown."""
    _shutdown_event.set()


def is_ocr_job_active(doc_id: str) -> bool:
    with _jobs_lock:
        return doc_id in _active_ocr_jobs


def _get_ocr_engine():
    """Lazily initializes a singleton RapidOCR engine (use_cls=False for faster CPU inference)."""
    global _ocr_engine, _ocr_init_failed
    if _ocr_engine is not None:
        return _ocr_engine
    if _ocr_init_failed:
        return None

    with _ocr_lock:
        if _ocr_engine is not None:
            return _ocr_engine
        if _ocr_init_failed:
            return None
        try:
            from rapidocr_onnxruntime import RapidOCR

            _ocr_engine = RapidOCR(use_cls=False)
            logger.info("RapidOCR ONNX engine initialized successfully (use_cls=False).")
            return _ocr_engine
        except Exception as e:
            _ocr_init_failed = True
            logger.warning("Failed to initialize RapidOCR engine: %s", e)
            return None


def is_ocr_available() -> bool:
    """Returns True if RapidOCR can be initialized."""
    return _get_ocr_engine() is not None


def _is_pixmap_blank(pix) -> bool:
    """Quickly checks whether a rendered page pixmap is uniformly blank/solid."""
    try:
        arr = np.frombuffer(pix.samples, dtype=np.uint8)
        if arr.size == 0:
            return True
        # Fast variance check on subsampled pixels
        sampled = arr[::16]
        return int(sampled.max()) - int(sampled.min()) < 10
    except Exception:
        return False


def ocr_pdf_page(page, dpi: int = 120) -> str:
    """
    Render a single PyMuPDF page at 120 DPI and extract text via RapidOCR.
    Skips genuinely blank pages and frees the pixmap immediately to bound memory usage.
    """
    engine = _get_ocr_engine()
    if engine is None:
        return ""

    pix = None
    try:
        pix = page.get_pixmap(dpi=dpi, alpha=False)
        if _is_pixmap_blank(pix):
            return ""
        img_bytes = pix.tobytes("png")
    except Exception as e:
        logger.warning("Failed to render PDF page for OCR: %s", e)
        return ""
    finally:
        pix = None

    try:
        result, _ = engine(img_bytes)
        if not result:
            return ""
        lines = [
            str(item[1]).strip()
            for item in result
            if item and len(item) >= 2 and str(item[1]).strip()
        ]
        return "\n".join(lines).strip()
    except Exception as e:
        logger.warning("RapidOCR page inference error: %s", e)
        return ""


def run_background_ocr_sync(
    doc_id: str,
    pdf_path: str,
    scanned_page_indices: List[int],
) -> Optional[Tuple[int, int]]:
    """
    Synchronously processes scanned pages one at a time in a worker thread,
    saving incremental progress to {doc_id}.json after every page.
    Returns (total_characters, total_words) on completion, or None if skipped/aborted.
    """
    with _jobs_lock:
        if doc_id in _active_ocr_jobs:
            logger.info("Skipping duplicate background OCR job for document %s.", doc_id)
            return None
        _active_ocr_jobs.add(doc_id)

    doc = None
    try:
        total_to_ocr = len(scanned_page_indices)
        data = load_document_json(doc_id, "")
        if not data:
            return None

        data["ocr_status"] = "processing"
        data["ocr_pages_done"] = 0
        data["ocr_pages_total"] = total_to_ocr
        data["ocr_error"] = None
        save_document_json(doc_id, "", data)

        doc = fitz.open(pdf_path)
        pages_list = data.get("pages", [])
        done_count = 0

        for page_idx in scanned_page_indices:
            if _shutdown_event.is_set():
                logger.info("Shutdown requested; stopping background OCR for %s at %d/%d.", doc_id, done_count, total_to_ocr)
                data["ocr_status"] = "failed"
                data["ocr_error"] = "Server shut down before OCR completed."
                save_document_json(doc_id, "", data)
                return None

            # Stop cleanly if document was deleted while OCR was running
            latest_check = load_document_json(doc_id, "")
            if latest_check is None:
                logger.info("Document %s deleted during OCR; stopping job.", doc_id)
                return None

            if page_idx < 0 or page_idx >= doc.page_count:
                done_count += 1
                continue

            page = doc.load_page(page_idx)
            ocr_text = ocr_pdf_page(page, dpi=120)

            if page_idx < len(pages_list):
                existing_text = str(pages_list[page_idx].get("text", "") or "").strip()
                if ocr_text:
                    merged_text = (
                        f"{existing_text}\n{ocr_text}".strip()
                        if existing_text
                        else ocr_text
                    )
                else:
                    merged_text = existing_text

                pages_list[page_idx]["text"] = merged_text
                pages_list[page_idx]["char_count"] = len(merged_text)
                pages_list[page_idx]["word_count"] = len(merged_text.split())

            done_count += 1
            total_chars = sum(int(p.get("char_count", 0)) for p in pages_list)
            total_words = sum(int(p.get("word_count", 0)) for p in pages_list)

            data["pages"] = pages_list
            data["total_characters"] = total_chars
            data["total_words"] = total_words
            data["ocr_pages_done"] = done_count
            data["ocr_note"] = f"Running OCR: {done_count}/{total_to_ocr} pages processed..."
            save_document_json(doc_id, "", data)

        total_chars = sum(int(p.get("char_count", 0)) for p in pages_list)
        total_words = sum(int(p.get("word_count", 0)) for p in pages_list)
        data["ocr_status"] = "completed"
        data["ocr_pages_done"] = total_to_ocr
        data["ocr_recommended"] = total_chars == 0
        data["ocr_error"] = None
        data["ocr_note"] = (
            f"Scanned PDF processed: OCR automatically extracted text from {total_to_ocr} page(s) using RapidOCR."
            if total_chars > 0
            else "Scanned PDF processed, but no readable text could be extracted."
        )
        save_document_json(doc_id, "", data)
        logger.info("Background OCR completed for %s (%d pages, %d chars).", doc_id, total_to_ocr, total_chars)
        return total_chars, total_words

    except Exception as e:
        logger.exception("Background OCR failed for %s: %s", doc_id, e)
        data = load_document_json(doc_id, "")
        if data is not None:
            data["ocr_status"] = "failed"
            data["ocr_error"] = str(e)
            data["ocr_note"] = f"Background OCR failed: {str(e)}"
            save_document_json(doc_id, "", data)
        return None
    finally:
        if doc is not None:
            try:
                doc.close()
            except Exception:
                pass
        with _jobs_lock:
            _active_ocr_jobs.discard(doc_id)


async def process_background_ocr_async(
    doc_id: str,
    pdf_path: str,
    scanned_page_indices: List[int],
) -> None:
    """
    Async FastAPI BackgroundTasks entrypoint:
    1. Runs CPU-bound OCR in a worker thread via asyncio.to_thread.
    2. Opens its own isolated AsyncSession to update PostgreSQL totals (never shares request DB session).
    """
    result = await asyncio.to_thread(
        run_background_ocr_sync,
        doc_id,
        pdf_path,
        scanned_page_indices,
    )
    if result is None:
        return

    total_chars, total_words = result
    try:
        from sqlalchemy import update
        from backend.app.db.session import async_session_maker
        from backend.app.models.document import Document

        async with async_session_maker() as session:
            stmt = (
                update(Document)
                .where(Document.id == doc_id)
                .values(total_characters=total_chars, total_words=total_words)
            )
            await session.execute(stmt)
            await session.commit()
    except Exception as e:
        logger.warning("Failed to update PostgreSQL document stats after OCR for %s: %s", doc_id, e)
