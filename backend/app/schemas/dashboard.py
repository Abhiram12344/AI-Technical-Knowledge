from typing import List, Optional
from pydantic import BaseModel
from app.schemas.document import DocumentResponse

class DashboardStatsResponse(BaseModel):
    total_documents: int
    total_questions: int
    total_chunks: int
    ai_status: str  # "Online" or "Offline"
    ai_model: str
    recent_documents: List[DocumentResponse] = []
    weekly_docs_count: int = 0
