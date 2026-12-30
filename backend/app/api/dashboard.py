from datetime import datetime, timedelta, timezone
from typing import List
import requests
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.dependencies import get_db, get_current_user
from app.database.models import User, Document, DocumentChunk, Message, Conversation, UserSettings, DocumentStatus
from app.schemas.dashboard import DashboardStatsResponse
from app.schemas.document import DocumentResponse
from app.rag.vector_store import UserVectorStore
from app.rag.llm_providers import OllamaProvider

_ollama_health = OllamaProvider()

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

@router.get("/stats", response_model=DashboardStatsResponse)
def get_dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Dynamically compute statistics for authenticated user's workspace:
    - Documents count
    - Total questions asked
    - Total indexed chunks
    - Live AI connection status
    - Recent documents
    """
    # 1. Total documents
    total_docs = db.query(Document).filter(Document.user_id == current_user.id).count()

    # 2. Total questions asked
    total_questions = db.query(Message).join(Conversation).filter(
        Conversation.user_id == current_user.id,
        Message.role == "user"
    ).count()

    # 3. Total indexed chunks
    vector_store = UserVectorStore(current_user.id)
    total_chunks = vector_store.total_chunks_count()
    if total_chunks == 0:
        total_chunks = db.query(DocumentChunk).filter(DocumentChunk.user_id == current_user.id).count()

    # 4. Weekly docs count
    one_week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    weekly_count = db.query(Document).filter(
        Document.user_id == current_user.id,
        Document.created_at >= one_week_ago
    ).count()

    # 5. Recent documents
    recent_docs = db.query(Document).filter(
        Document.user_id == current_user.id
    ).order_by(Document.created_at.desc()).limit(5).all()

    # 6. Check TTL-cached Ollama status (avoids blocking HTTP calls on every dashboard load)
    user_settings = db.query(UserSettings).filter(UserSettings.user_id == current_user.id).first()
    ollama_url = user_settings.ollama_url if user_settings else settings.OLLAMA_BASE_URL
    model_name = user_settings.ollama_model if user_settings else settings.OLLAMA_MODEL

    health = _ollama_health.check_health(base_url=ollama_url, model_name=model_name)
    ai_status = "Online" if health.get("connected") else "Offline"

    return DashboardStatsResponse(
        total_documents=total_docs,
        total_questions=total_questions,
        total_chunks=total_chunks,
        ai_status=ai_status,
        ai_model=model_name,
        recent_documents=[DocumentResponse.model_validate(d) for d in recent_docs],
        weekly_docs_count=weekly_count
    )
