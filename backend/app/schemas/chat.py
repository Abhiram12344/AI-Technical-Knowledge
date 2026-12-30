from typing import Optional, List, Any
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict

class SourceCitation(BaseModel):
    document_id: int
    document_name: str
    page_number: int
    similarity_score: float
    chunk_id: int
    snippet: Optional[str] = None

class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1)
    conversation_id: Optional[int] = None
    selected_document_ids: Optional[List[int]] = None  # None or empty = all user documents
    answer_style: str = "Technical"  # "Simple", "Technical", "Interview", "Detailed"
    provider: Optional[str] = None  # "ollama" or "gemini"
    top_k: Optional[int] = None
    similarity_threshold: Optional[float] = None

class MessageResponse(BaseModel):
    id: int
    conversation_id: int
    role: str
    content: str
    sources: Optional[List[SourceCitation]] = []
    latency_seconds: Optional[float] = 0.0
    retrieved_chunks_count: int = 0
    top_similarity: Optional[float] = 0.0
    model_name: str = "Local LLM"
    answer_style: str = "Technical"
    feedback: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class ConversationSummary(BaseModel):
    id: int
    title: str
    message_count: int = 0
    last_message_preview: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

class ConversationDetail(BaseModel):
    id: int
    title: str
    messages: List[MessageResponse] = []
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

class MessageFeedbackRequest(BaseModel):
    feedback: str  # "up", "down", or "none"
