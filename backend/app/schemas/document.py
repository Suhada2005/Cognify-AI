from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class ExtractedPage(BaseModel):
    page_number: int = Field(..., description="1-indexed page number of the document")
    text: str = Field(..., description="Extracted plain text content from this page")
    char_count: int = Field(..., description="Number of characters extracted from this page")
    word_count: int = Field(..., description="Number of words extracted from this page")
    has_images: bool = Field(default=False, description="Whether this page contains raster images")


class DocumentMetadata(BaseModel):
    title: Optional[str] = Field(default=None, description="Embedded document title from PDF metadata")
    author: Optional[str] = Field(default=None, description="Document author from PDF metadata")
    subject: Optional[str] = Field(default=None, description="Document subject")
    creator: Optional[str] = Field(default=None, description="Application that created original document")
    producer: Optional[str] = Field(default=None, description="PDF producer engine")
    creation_date: Optional[str] = Field(default=None, description="Creation timestamp in PDF metadata")


class DocumentUploadResponse(BaseModel):
    id: str = Field(..., description="Unique document ID (UUID)")
    original_filename: str = Field(..., description="Sanitized original filename")
    stored_filename: str = Field(..., description="Safe filename used in backend storage")
    file_size_bytes: int = Field(..., description="Document size in bytes")
    file_size_formatted: str = Field(..., description="Human-readable file size (e.g. 1.2 MB)")
    page_count: int = Field(..., description="Total pages in the PDF")
    total_characters: int = Field(..., description="Total character count across all pages")
    total_words: int = Field(..., description="Total word count across all pages")
    is_scanned: bool = Field(
        default=False,
        description="True if the PDF appears scanned or image-only (little to no selectable text)",
    )
    ocr_recommended: bool = Field(
        default=False,
        description="True if OCR pipeline is needed to extract textual content",
    )
    ocr_note: Optional[str] = Field(
        default=None,
        description="Clarification of OCR requirements when scanned content is detected",
    )
    ocr_status: Optional[str] = Field(
        default=None,
        description="Background OCR job status: pending, processing, completed, failed",
    )
    ocr_pages_done: int = Field(
        default=0,
        description="Number of scanned pages processed by background OCR",
    )
    ocr_pages_total: int = Field(
        default=0,
        description="Total scanned pages queued for background OCR",
    )
    ocr_error: Optional[str] = Field(
        default=None,
        description="Error detail if background OCR failed",
    )
    metadata: DocumentMetadata = Field(..., description="Embedded PDF metadata")
    pages: List[ExtractedPage] = Field(..., description="Extracted text and metadata broken down page-by-page")
    uploaded_at: datetime = Field(..., description="Timestamp of document ingestion")
