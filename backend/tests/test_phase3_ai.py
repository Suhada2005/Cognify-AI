import os
import sys
sys.path.insert(0, os.path.abspath("."))
import json
import asyncio
import urllib.request
import urllib.error
from backend.app.schemas.document import ExtractedPage
from backend.app.services.ai.base import BaseLLMService
from backend.app.services.ai.openai_provider import OpenAILLMService
from backend.app.services.ai.exceptions import AIConfigurationError

BASE_URL = "http://127.0.0.1:8000"


def test_ai_status():
    print("\n--- 1. Testing GET /api/ai/status ---")
    req = urllib.request.Request(f"{BASE_URL}/api/ai/status")
    with urllib.request.urlopen(req) as resp:
        assert resp.status == 200
        data = json.loads(resp.read().decode())
        print("AI Status Response:", data)
        assert "provider" in data
        assert "is_configured" in data
        assert "message" in data
        print("[PASSED] GET /api/ai/status")


def test_missing_api_key_summary():
    print("\n--- 2. Testing POST /api/documents/{id}/summary (Missing API Key) ---")
    req = urllib.request.Request(
        f"{BASE_URL}/api/documents/80806521-c09f-44a8-acbe-c2d0b8d95d83/summary",
        data=b"{}",
        method="POST",
    )
    req.add_header("Content-Type", "application/json")
    try:
        urllib.request.urlopen(req)
        assert False, "Expected HTTP 503 Service Unavailable"
    except urllib.error.HTTPError as e:
        assert e.code == 503
        data = json.loads(e.read().decode())
        print("Received expected 503 Error:", data["detail"])
        assert data["detail"]["error"] == "AI_KEY_NOT_CONFIGURED"
        assert "setup_guide" in data["detail"]
        print("[PASSED] Missing API Key Summary Check (503 Service Unavailable with setup guide)")


def test_missing_api_key_notes():
    print("\n--- 3. Testing POST /api/documents/{id}/notes (Missing API Key) ---")
    req = urllib.request.Request(
        f"{BASE_URL}/api/documents/80806521-c09f-44a8-acbe-c2d0b8d95d83/notes",
        data=b"{}",
        method="POST",
    )
    req.add_header("Content-Type", "application/json")
    try:
        urllib.request.urlopen(req)
        assert False, "Expected HTTP 503 Service Unavailable"
    except urllib.error.HTTPError as e:
        assert e.code == 503
        data = json.loads(e.read().decode())
        print("Received expected 503 Error:", data["detail"])
        assert data["detail"]["error"] == "AI_KEY_NOT_CONFIGURED"
        print("[PASSED] Missing API Key Notes Check (503 Service Unavailable with setup guide)")


def test_scanned_pdf_ai_rejection():
    print("\n--- 4. Testing POST /api/documents/{scanned_id}/summary (Unreadable/Scanned PDF) ---")
    req = urllib.request.Request(
        f"{BASE_URL}/api/documents/b12338e5-4e75-4afc-87a4-9346094f3463/summary",
        data=b"{}",
        method="POST",
    )
    req.add_header("Content-Type", "application/json")
    try:
        urllib.request.urlopen(req)
        assert False, "Expected HTTP 400 Bad Request"
    except urllib.error.HTTPError as e:
        assert e.code == 400
        data = json.loads(e.read().decode())
        print("Received expected 400 Error:", data["detail"])
        assert "scanned PDF" in data["detail"]
        print("[PASSED] Unreadable/Scanned PDF AI Rejection Check")


def test_page_citation_formatting():
    print("\n--- 5. Testing BaseLLMService Page Delimiter & Citation Preservation ---")
    pages = [
        ExtractedPage(page_number=1, text="Introduction to Synaptic Plasticity", char_count=35, word_count=4, has_images=False),
        ExtractedPage(page_number=2, text="Long-term potentiation mechanisms", char_count=35, word_count=4, has_images=False),
    ]
    service = OpenAILLMService(api_key="test-key-placeholder")
    formatted = service.format_pages_text(pages)
    print("Formatted Chunks Preview:\n", formatted)
    assert "--- [Page 1] ---" in formatted
    assert "--- [Page 2] ---" in formatted
    assert "Introduction to Synaptic Plasticity" in formatted
    assert "Long-term potentiation mechanisms" in formatted
    print("[PASSED] Page Citation Preservation Formatting")


def test_llm_service_initialization_validation():
    print("\n--- 6. Testing LLM Service Constructor Validation ---")
    try:
        OpenAILLMService(api_key="")
        assert False, "Expected AIConfigurationError on empty key"
    except AIConfigurationError as e:
        print("Successfully caught constructor error:", str(e))
        assert "OPENAI_API_KEY" in str(e)
        print("[PASSED] LLM Constructor Key Validation")


if __name__ == "__main__":
    test_ai_status()
    test_missing_api_key_summary()
    test_missing_api_key_notes()
    test_scanned_pdf_ai_rejection()
    test_page_citation_formatting()
    test_llm_service_initialization_validation()
    print("\n==========================================")
    print("ALL 6 PHASE 3 AI TESTS PASSED 100%")
    print("==========================================")
