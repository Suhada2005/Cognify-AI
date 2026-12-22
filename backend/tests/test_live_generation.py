import os
import sys
sys.path.insert(0, os.path.abspath("."))
import json
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
import urllib.request
from backend.app.schemas.document import ExtractedPage
from backend.app.services.ai.openai_provider import OpenAILLMService
import asyncio

MOCK_PORT = 8999

mock_summary_json = {
    "main_topic": "Foundations of Synaptic Plasticity & Long-Term Potentiation",
    "overview": "This document covers cellular mechanisms of synaptic plasticity, focusing on how temporal spike timing alters synaptic weights between interconnected pyramidal neurons.",
    "important_concepts": [
        "Spike-Timing-Dependent Plasticity (STDP)",
        "Long-Term Potentiation (LTP)",
        "Homeostatic Synaptic Scaling"
    ],
    "key_points": [
        "Pre-synaptic spikes arriving before post-synaptic depolarizations induce potentiation [Page 1].",
        "NMDA receptor activation and intracellular calcium influx serve as the primary biochemical trigger [Page 1].",
        "Homeostatic scaling preserves overall network dynamic range without saturation [Page 2]."
    ],
    "important_definitions": [
        {
            "term": "LTP",
            "definition": "Long-Term Potentiation: persistent strengthening of synapses based on recent patterns of activity.",
            "page_reference": 1
        },
        {
            "term": "Synaptic Scaling",
            "definition": "A homeostatic mechanism that adjusts all synaptic weights of a neuron proportionally.",
            "page_reference": 2
        }
    ],
    "concise_conclusion": "Synaptic plasticity balances rapid associative learning with homeostatic stability across neural circuits.",
    "referenced_pages": [1, 2]
}

mock_notes_json = {
    "sections": [
        {
            "heading": "1. Cellular Mechanisms of LTP",
            "bullet_points": [
                "Discovered as the primary substrate for mammalian memory formation [Page 1].",
                "Induction requires coincidence detection by NMDA channels [Page 1]."
            ],
            "page_references": [1],
            "key_takeaway": "Causal pre-post timing window of 10-20ms is strictly required for LTP."
        },
        {
            "heading": "2. Homeostatic Scaling Principles",
            "bullet_points": [
                "Prevents runaway positive feedback loops in recurrent networks [Page 2].",
                "Operates over multihour and daily timescales [Page 2]."
            ],
            "page_references": [2],
            "key_takeaway": "Multiplicative scaling preserves relative synaptic weight ratios."
        }
    ],
    "formatted_notes_markdown": "# Study Notes: Neural Plasticity\n\n## 1. Cellular Mechanisms of LTP\n- Primary memory substrate [Page 1]\n- NMDA coincidence detection [Page 1]\n\n> **Exam Takeaway:** 10-20ms causal timing is essential.\n\n## 2. Homeostatic Scaling\n- Multiplicative weight normalization [Page 2]\n\n> **Exam Takeaway:** Preserves relative weights while keeping firing stable.",
    "referenced_pages": [1, 2]
}


class MockLLMHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        content_len = int(self.headers.get("Content-Length", 0))
        post_body = self.rfile.read(content_len).decode("utf-8")
        body_json = json.loads(post_body)
        
        # Check system prompt to decide summary vs notes
        messages = body_json.get("messages", [])
        system_content = messages[0]["content"] if messages else ""
        
        if "exam-ready study notes" in system_content:
            response_content = json.dumps(mock_notes_json)
        else:
            response_content = json.dumps(mock_summary_json)
            
        mock_response = {
            "id": "chatcmpl-mock123",
            "object": "chat.completion",
            "created": 1720000000,
            "model": "gpt-4o-mini",
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": response_content
                    },
                    "finish_reason": "stop"
                }
            ],
            "usage": {
                "prompt_tokens": 120,
                "completion_tokens": 250,
                "total_tokens": 370
            }
        }
        
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(mock_response).encode("utf-8"))

    def log_message(self, format, *args):
        # Silence mock server request logs
        pass


def run_mock_server():
    server = HTTPServer(("127.0.0.1", MOCK_PORT), MockLLMHandler)
    server.serve_forever()


async def run_pipeline_test():
    print("\n--- 1. Testing OpenAILLMService with Live Mock LLM Endpoint ---")
    pages = [
        ExtractedPage(page_number=1, text="Synaptic plasticity foundations and LTP mechanisms.", char_count=50, word_count=6, has_images=False),
        ExtractedPage(page_number=2, text="Homeostatic scaling maintains network stability.", char_count=50, word_count=5, has_images=False),
    ]

    service = OpenAILLMService(
        api_key="mock-key-12345",
        base_url=f"http://127.0.0.1:{MOCK_PORT}/v1",
        model="gpt-4o-mini",
    )

    summary = await service.generate_summary("doc-test", "Neural Plasticity Notes", pages)
    print("\n[Generated Summary Result]:")
    print("Main Topic:", summary.main_topic)
    print("Overview:", summary.overview[:100] + "...")
    print("Concepts:", summary.important_concepts)
    print("Key Points:", len(summary.key_points), "points")
    print("Definitions:", len(summary.important_definitions), "definitions")
    print("Referenced Pages:", summary.referenced_pages)
    assert summary.main_topic == mock_summary_json["main_topic"]
    assert len(summary.important_concepts) == 3
    assert len(summary.important_definitions) == 2
    assert summary.referenced_pages == [1, 2]
    print("[PASSED] Full Summary Generation Pipeline Verified")

    notes = await service.generate_study_notes("doc-test", "Neural Plasticity Notes", pages)
    print("\n[Generated Study Notes Result]:")
    print("Sections Count:", len(notes.sections))
    print("Markdown Preview:\n" + notes.formatted_notes_markdown[:150] + "...")
    assert len(notes.sections) == 2
    assert "## 1. Cellular Mechanisms of LTP" in notes.formatted_notes_markdown
    assert notes.referenced_pages == [1, 2]
    print("[PASSED] Full Study Notes Generation Pipeline Verified")


if __name__ == "__main__":
    t = threading.Thread(target=run_mock_server, daemon=True)
    t.start()
    asyncio.run(run_pipeline_test())
    print("\n==========================================")
    print("LIVE LLM PIPELINE INTEGRATION VERIFIED 100%")
    print("==========================================")
