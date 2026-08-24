from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, ConfigDict
from app.database.models import DocumentStatus

class DocumentChunkResponse(BaseModel):
    id: int
    document_id: int
    page_number: int
    chunk_index: int
    content: str
    token_count: int
    embedding_dimension: int = 384
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class DocumentResponse(BaseModel):
    id: int
    user_id: int
    filename: str
    file_size: int
    page_count: int
    chunk_count: int
    status: DocumentStatus
    status_progress: int
    status_message: str
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

class DocumentDetailResponse(DocumentResponse):
    chunks: List[DocumentChunkResponse] = []

class DocumentUploadResponse(BaseModel):
    message: str
    document: DocumentResponse
