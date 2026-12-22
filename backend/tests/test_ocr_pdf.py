import os
import sys
import io
import time
import unittest
import pymupdf as fitz
from PIL import Image, ImageDraw, ImageFont

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.config import settings
from backend.app.services.ai.factory import set_active_provider
from backend.app.services.ocr_service import (
    run_background_ocr_sync,
    _active_ocr_jobs,
    _jobs_lock,
)
from backend.app.services.storage_service import load_document_json, save_document_json


def _create_scanned_image_pdf(page_texts: list[str]) -> bytes:
    """Creates a multi-page image-only PDF with ZERO selectable text."""
    doc = fitz.open()
    for text in page_texts:
        img = Image.new("RGB", (1200, 400), color=(255, 255, 255))
        draw = ImageDraw.Draw(img)
        try:
            font = ImageFont.truetype("arial.ttf", 34)
        except Exception:
            font = ImageFont.load_default()
        draw.text((40, 80), text, fill=(0, 0, 0), font=font)

        buf = io.BytesIO()
        img.save(buf, format="PNG")
        img_bytes = buf.getvalue()

        page = doc.new_page(width=612, height=250)
        page.insert_image(fitz.Rect(0, 0, 612, 250), stream=img_bytes)

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def _create_selectable_text_pdf(text: str) -> bytes:
    """Creates a normal selectable-text PDF."""
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72, 100), text, fontsize=14)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


class TestOCRAndPDFPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.created_doc_ids: list[str] = []

    @classmethod
    def tearDownClass(cls):
        for doc_id in cls.created_doc_ids:
            cls.client.delete(f"/api/documents/{doc_id}")

    def test_01_normal_selectable_text_pdf_preserved(self):
        pdf_bytes = _create_selectable_text_pdf(
            "Mitochondria generate ATP via oxidative phosphorylation across the inner membrane."
        )
        res = self.client.post(
            "/api/documents",
            files={"file": ("normal_biology.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        )
        self.assertEqual(res.status_code, 201, res.text)
        data = res.json()
        self.created_doc_ids.append(data["id"])

        self.assertFalse(data["is_scanned"])
        self.assertFalse(data["ocr_recommended"])
        self.assertEqual(data["ocr_status"], "completed")
        self.assertEqual(data["ocr_pages_total"], 0)
        self.assertIn("Mitochondria", data["pages"][0]["text"])
        print("  [PASS] Normal selectable-text PDF preserved with immediate completed status")

    def test_02_multipage_scanned_pdf_background_ocr_and_polling(self):
        scanned_pdf = _create_scanned_image_pdf([
            "Neuroplasticity: Synaptic pruning refines neural circuits during learning.",
            "Long-Term Potentiation strengthens synapses via NMDA receptor activation.",
        ])

        # Verify raw PyMuPDF sees 0 selectable text
        raw_doc = fitz.open(stream=scanned_pdf, filetype="pdf")
        self.assertEqual(raw_doc.page_count, 2)
        self.assertEqual(raw_doc[0].get_text("text").strip(), "")
        raw_doc.close()

        # Upload scanned PDF -> returns HTTP 201 immediately (TestClient executes BackgroundTasks before returning)
        res = self.client.post(
            "/api/documents",
            files={"file": ("scanned_lecture.pdf", io.BytesIO(scanned_pdf), "application/pdf")},
        )
        self.assertEqual(res.status_code, 201, res.text)
        upload_data = res.json()
        doc_id = upload_data["id"]
        self.created_doc_ids.append(doc_id)

        self.assertTrue(upload_data["is_scanned"])
        self.assertEqual(upload_data["ocr_pages_total"], 2)

        # Poll GET /api/documents/{id} until completed
        polled = None
        for _ in range(10):
            poll_res = self.client.get(f"/api/documents/{doc_id}")
            self.assertEqual(poll_res.status_code, 200)
            polled = poll_res.json()
            if polled["ocr_status"] in ("completed", "failed"):
                break
            time.sleep(0.5)

        self.assertIsNotNone(polled)
        self.assertEqual(polled["ocr_status"], "completed")
        self.assertEqual(polled["ocr_pages_done"], 2)
        self.assertEqual(polled["ocr_pages_total"], 2)
        self.assertFalse(polled["ocr_recommended"])
        self.assertGreater(polled["total_characters"], 40)
        print(f"  [PASS] Background OCR completed 2/2 pages ({polled['total_characters']} chars)")

        # Verify AI Summary & Study Notes reuse cached OCR text
        if settings.GEMINI_API_KEY:
            set_active_provider("gemini")
            sum_res = self.client.post(f"/api/documents/{doc_id}/summary")
            self.assertEqual(sum_res.status_code, 200, sum_res.text)
            self.assertTrue(len(sum_res.json()["overview"]) > 0)
            print("  [PASS] Scanned PDF AI Summary generated from background OCR text")

            notes_res = self.client.post(f"/api/documents/{doc_id}/notes")
            self.assertEqual(notes_res.status_code, 200, notes_res.text)
            self.assertGreater(len(notes_res.json()["sections"]), 0)
            print("  [PASS] Scanned PDF AI Study Notes generated from background OCR text")

    def test_03_duplicate_job_prevention_and_failure_status(self):
        # Create a selectable doc first so we have a valid JSON record
        pdf_bytes = _create_scanned_image_pdf(["Test failure handling"])
        res = self.client.post(
            "/api/documents",
            files={"file": ("failure_check.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        )
        self.assertEqual(res.status_code, 201)
        doc_id = res.json()["id"]
        self.created_doc_ids.append(doc_id)

        # 1. Duplicate job prevention
        with _jobs_lock:
            _active_ocr_jobs.add(doc_id)
        try:
            dup_result = run_background_ocr_sync(doc_id, "nonexistent.pdf", [0])
            self.assertIsNone(dup_result)
        finally:
            with _jobs_lock:
                _active_ocr_jobs.discard(doc_id)

        # 2. Failure handling on missing/corrupt PDF path
        fail_res = run_background_ocr_sync(doc_id, "missing_file_path.pdf", [0])
        self.assertIsNone(fail_res)
        doc_json = load_document_json(doc_id, "")
        self.assertEqual(doc_json["ocr_status"], "failed")
        self.assertIsNotNone(doc_json["ocr_error"])

        # 3. 409 Conflict when summary is requested while OCR is still processing with 0 chars
        doc_json["ocr_status"] = "processing"
        doc_json["ocr_pages_done"] = 1
        doc_json["ocr_pages_total"] = 5
        for p in doc_json["pages"]:
            p["text"] = ""
            p["char_count"] = 0
        save_document_json(doc_id, "", doc_json)

        conflict_res = self.client.post(f"/api/documents/{doc_id}/summary")
        self.assertEqual(conflict_res.status_code, 409)
        self.assertIn("1/5 pages processed", conflict_res.json()["detail"])
        print("  [PASS] Duplicate job guard, OCR failure state, and 409 processing guard verified")


if __name__ == "__main__":
    unittest.main()
