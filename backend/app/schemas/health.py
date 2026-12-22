from typing import Optional
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = Field(default="ok", description="Operational status of backend service")
    version: str = Field(..., description="Application semantic version")
    environment: str = Field(..., description="Current running environment")
    database: bool = Field(default=True, description="Database connectivity status")
    database_engine: str = Field(default="postgresql", description="Active database engine")
    pymupdf_installed: bool = Field(default=True, description="PyMuPDF engine availability")
    upload_limit_mb: Optional[int] = Field(
        default=None,
        description="Configured maximum upload file size in megabytes, or None for unlimited",
    )
