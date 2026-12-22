import os
import re
import json
import uuid
from pathlib import Path
from typing import Optional, Dict, Any
from backend.app.config import settings


def sanitize_filename(filename: str) -> str:
    """
    Sanitize an uploaded filename to prevent directory traversal and invalid chars.
    """
    clean_name = os.path.basename(filename)
    clean_name = re.sub(r"[^a-zA-Z0-9._-]", "_", clean_name)
    if not clean_name or clean_name == ".":
        clean_name = f"document_{uuid.uuid4().hex[:8]}.pdf"
    return clean_name


def generate_safe_storage_name(original_filename: str) -> str:
    """
    Generate an immutable, collision-free storage filename using UUID4.
    """
    doc_id = str(uuid.uuid4())
    return f"{doc_id}.pdf"


def format_file_size(size_in_bytes: int) -> str:
    """
    Convert raw bytes into a human-readable string.
    """
    if size_in_bytes < 1024:
        return f"{size_in_bytes} B"
    elif size_in_bytes < 1024 * 1024:
        return f"{size_in_bytes / 1024:.1f} KB"
    else:
        return f"{size_in_bytes / (1024 * 1024):.1f} MB"


def save_uploaded_file(file_bytes: bytes, safe_filename: str) -> Path:
    """
    Persist uploaded binary data to the designated backend storage directory.
    """
    dest_path = settings.storage_path / safe_filename
    with open(dest_path, "wb") as f:
        f.write(file_bytes)
    return dest_path


def save_document_json(doc_id: str, filename_suffix: str, data: Dict[str, Any]) -> Path:
    """
    Persist structured document records, summaries, or notes atomically as JSON.
    """
    import time
    filename = f"{doc_id}_{filename_suffix}.json" if filename_suffix else f"{doc_id}.json"
    dest_path = settings.storage_path / filename
    temp_path = settings.storage_path / f"{filename}.tmp"
    with open(temp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)
    for attempt in range(5):
        try:
            os.replace(temp_path, dest_path)
            return dest_path
        except PermissionError:
            if attempt < 4:
                time.sleep(0.05 * (attempt + 1))
            else:
                with open(dest_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2, default=str)
                if temp_path.exists():
                    temp_path.unlink(missing_ok=True)
    return dest_path


def load_document_json(doc_id: str, filename_suffix: str = "") -> Optional[Dict[str, Any]]:
    """
    Load persisted document record, summary, or study notes JSON.
    """
    filename = f"{doc_id}_{filename_suffix}.json" if filename_suffix else f"{doc_id}.json"
    dest_path = settings.storage_path / filename
    if not dest_path.exists():
        return None
    try:
        with open(dest_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def get_stored_pdf_path(doc_id: str) -> Optional[Path]:
    """
    Retrieve local path of stored PDF file by UUID.
    """
    path = settings.storage_path / f"{doc_id}.pdf"
    return path if path.exists() else None


def delete_document_files(doc_id: str) -> None:
    """
    Safely delete the stored PDF and its cached JSON records (extracted pages, summary, notes).
    """
    candidates = [
        settings.storage_path / f"{doc_id}.pdf",
        settings.storage_path / f"{doc_id}.json",
        settings.storage_path / f"{doc_id}_summary.json",
        settings.storage_path / f"{doc_id}_notes.json",
    ]
    for path in candidates:
        if path.exists():
            try:
                path.unlink()
            except Exception:
                pass
