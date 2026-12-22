import io
import os
import json
import urllib.request
import urllib.error
import pymupdf as fitz

BASE_URL = "http://127.0.0.1:8000"


def send_multipart_upload(url: str, filename: str, content: bytes, mime_type: str = "application/pdf"):
    boundary = "----WebKitFormBoundaryCognifyAI7MA4YWxkTrZu0gW"
    body = io.BytesIO()
    body.write(f"--{boundary}\r\n".encode("utf-8"))
    body.write(
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'.encode("utf-8")
    )
    body.write(f"Content-Type: {mime_type}\r\n\r\n".encode("utf-8"))
    body.write(content)
    body.write(f"\r\n--{boundary}--\r\n".encode("utf-8"))

    req = urllib.request.Request(url, data=body.getvalue(), method="POST")
    req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
    return req


def test_health():
    print("\n--- 1. Testing GET /health ---")
    req = urllib.request.Request(f"{BASE_URL}/health")
    with urllib.request.urlopen(req) as resp:
        assert resp.status == 200
        data = json.loads(resp.read().decode())
        print("Response:", data)
        assert data["status"] == "ok"
        assert data["pymupdf_installed"] is True
        assert data["upload_limit_mb"] is None  # Unlimited upload size by default
        print("[PASSED]")


def test_valid_pdf_upload():
    print("\n--- 2. Testing POST /api/documents (Valid Multi-Page PDF) ---")
    # Generate in-memory 2-page PDF with PyMuPDF
    doc = fitz.open()
    
    # Page 1
    p1 = doc.new_page()
    p1.insert_text(fitz.Point(72, 72), "Cognify AI Chapter 1: Foundations of Neural Plasticity.")
    p1.insert_text(fitz.Point(72, 100), "Long-term potentiation requires pre-synaptic causal firing.")
    
    # Page 2
    p2 = doc.new_page()
    p2.insert_text(fitz.Point(72, 72), "Chapter 2: Computational Models of Synaptic Scaling.")
    p2.insert_text(fitz.Point(72, 100), "Homeostatic plasticity maintains network stability over extended intervals.")
    
    doc.set_metadata({"title": "Neural Plasticity Notes", "author": "Cognify Researcher"})
    pdf_bytes = doc.write()
    doc.close()

    req = send_multipart_upload(f"{BASE_URL}/api/documents", "neural_plasticity.pdf", pdf_bytes)
    with urllib.request.urlopen(req) as resp:
        assert resp.status == 201
        data = json.loads(resp.read().decode())
        print("Document ID:", data["id"])
        print("Page count:", data["page_count"])
        print("Total characters:", data["total_characters"])
        print("Total words:", data["total_words"])
        print("Pages extracted:")
        for page in data["pages"]:
            print(f"  Page {page['page_number']}: {page['char_count']} chars, {page['word_count']} words | Excerpt: {page['text'][:50]}...")
            assert page["page_number"] in [1, 2]
            assert len(page["text"]) > 0

        assert data["page_count"] == 2
        assert data["is_scanned"] is False
        assert data["metadata"]["title"] == "Neural Plasticity Notes"
        print("[PASSED] POST /api/documents (Valid PDF)")


def test_invalid_file_extension():
    print("\n--- 3. Testing POST /api/documents (Invalid File Extension) ---")
    req = send_multipart_upload(f"{BASE_URL}/api/documents", "notes.txt", b"plain text notes", "text/plain")
    try:
        urllib.request.urlopen(req)
        assert False, "Expected 400 Bad Request"
    except urllib.error.HTTPError as e:
        assert e.code == 400
        error_data = json.loads(e.read().decode())
        print("Received expected 400 Error:", error_data["detail"])
        assert "Only standard PDF documents (.pdf) are supported" in error_data["detail"]
        print("[PASSED] Invalid File Extension Check")


def test_corrupted_pdf():
    print("\n--- 4. Testing POST /api/documents (Corrupted PDF / Bad Magic Bytes) ---")
    # File named .pdf but containing corrupted junk
    corrupted_bytes = b"CORRUPTED_NOT_A_REAL_PDF_DATA_STREAM_1234567890"
    req = send_multipart_upload(f"{BASE_URL}/api/documents", "corrupted.pdf", corrupted_bytes)
    try:
        urllib.request.urlopen(req)
        assert False, "Expected 400 Bad Request"
    except urllib.error.HTTPError as e:
        assert e.code == 400
        error_data = json.loads(e.read().decode())
        print("Received expected 400 Error:", error_data["detail"])
        assert "valid PDF signature" in error_data["detail"]
        print("[PASSED] Corrupted PDF Validation")


def test_empty_pdf():
    print("\n--- 5. Testing POST /api/documents (Empty 0-Byte PDF) ---")
    req = send_multipart_upload(f"{BASE_URL}/api/documents", "empty.pdf", b"")
    try:
        urllib.request.urlopen(req)
        assert False, "Expected 400 Bad Request"
    except urllib.error.HTTPError as e:
        assert e.code == 400
        error_data = json.loads(e.read().decode())
        print("Received expected 400 Error:", error_data["detail"])
        assert "empty (0 bytes)" in error_data["detail"]
        print("[PASSED] Empty PDF Check")


def test_scanned_image_pdf():
    print("\n--- 6. Testing POST /api/documents (Scanned / Image-Only PDF) ---")
    # Create a PDF with a raster drawing / image and NO text
    doc = fitz.open()
    page = doc.new_page()
    # Draw shapes/pixmap but zero text
    pix = fitz.Pixmap(fitz.csRGB, (0, 0, 100, 100), 1)
    page.insert_image(page.rect, pixmap=pix)
    pdf_bytes = doc.write()
    doc.close()

    req = send_multipart_upload(f"{BASE_URL}/api/documents", "scanned_lecture.pdf", pdf_bytes)
    with urllib.request.urlopen(req) as resp:
        assert resp.status == 201
        data = json.loads(resp.read().decode())
        print("is_scanned:", data["is_scanned"])
        print("ocr_recommended:", data["ocr_recommended"])
        print("ocr_note:", data["ocr_note"])
        assert data["is_scanned"] is True
        assert data["ocr_recommended"] is True
        assert "OCR is not implemented in Phase 2" in data["ocr_note"]
        print("[PASSED] Scanned / Image-Only Detection")


def test_large_pdf_upload_over_10mb():
    print("\n--- 7. Testing POST /api/documents (Large PDF > 10 MB - No Upload Limit) ---")
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text(fitz.Point(72, 72), "Cognify AI Large Document Test (> 10 MB).")
    page.insert_text(fitz.Point(72, 100), "This document tests the removal of arbitrary 10 MB restrictions.")

    # Embed ~11 MB stream into the PDF to exceed 10 MB
    large_payload = os.urandom(11 * 1024 * 1024)
    doc.embfile_add("payload.bin", large_payload, filename="payload.bin")
    doc.set_metadata({"title": "Large Uncapped PDF Document", "author": "Cognify Tester"})
    pdf_bytes = doc.write(deflate=False)
    doc.close()

    print(f"Generated test PDF size: {len(pdf_bytes) / (1024 * 1024):.2f} MB")
    assert len(pdf_bytes) > 10 * 1024 * 1024, "Test document must be greater than 10 MB"

    req = send_multipart_upload(f"{BASE_URL}/api/documents", "large_uncapped_doc.pdf", pdf_bytes)
    with urllib.request.urlopen(req) as resp:
        assert resp.status == 201
        data = json.loads(resp.read().decode())
        print("Document ID:", data["id"])
        print("Reported size:", data["file_size_formatted"])
        print("Page count:", data["page_count"])
        assert data["page_count"] == 1
        assert data["file_size_bytes"] == len(pdf_bytes)
        assert "MB" in data["file_size_formatted"]
        print("[PASSED] Large PDF Upload (> 10 MB succeeded without HTTP 413)")


if __name__ == "__main__":
    test_health()
    test_valid_pdf_upload()
    test_invalid_file_extension()
    test_corrupted_pdf()
    test_empty_pdf()
    test_scanned_image_pdf()
    test_large_pdf_upload_over_10mb()
    print("\n==========================================")
    print("ALL 7 BACKEND VALIDATION SUITES PASSED 100%")
    print("==========================================")
