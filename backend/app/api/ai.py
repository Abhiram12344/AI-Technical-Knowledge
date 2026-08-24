import logging
import requests
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.dependencies import get_db, get_current_user
from app.database.models import User, UserSettings
from app.schemas.settings import UserSettingsResponse, UserSettingsUpdate, AIStatusResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ai", tags=["AI"])

@router.get("/status", response_model=AIStatusResponse)
def get_ai_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Check local Ollama server connectivity and model availability."""
    user_settings = db.query(UserSettings).filter(UserSettings.user_id == current_user.id).first()
    ollama_url = user_settings.ollama_url if user_settings else settings.OLLAMA_BASE_URL
    current_model = user_settings.ollama_model if user_settings else settings.OLLAMA_MODEL

    try:
        resp = requests.get(f"{ollama_url.rstrip('/')}/api/tags", timeout=2)
        if resp.status_code == 200:
            data = resp.json()
            models = [m.get("name") for m in data.get("models", [])]
            return AIStatusResponse(
                connected=True,
                status_text="Connected",
                ollama_url=ollama_url,
                current_model=current_model,
                available_models=models if models else [current_model],
                error=None
            )
        else:
            return AIStatusResponse(
                connected=False,
                status_text="Offline",
                ollama_url=ollama_url,
                current_model=current_model,
                available_models=["llama3", "mistral", "qwen2", "gemma2", "phi3"],
                error=f"Ollama returned status code {resp.status_code}"
            )
    except Exception as e:
        return AIStatusResponse(
            connected=False,
            status_text="Offline",
            ollama_url=ollama_url,
            current_model=current_model,
            available_models=["llama3", "mistral", "qwen2", "gemma2", "phi3"],
            error="Ollama is not running. Start with 'ollama serve'."
        )

@router.get("/settings", response_model=UserSettingsResponse)
def get_user_settings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get current user's RAG and AI settings."""
    user_settings = db.query(UserSettings).filter(UserSettings.user_id == current_user.id).first()
    if not user_settings:
        user_settings = UserSettings(user_id=current_user.id)
        db.add(user_settings)
        db.commit()
        db.refresh(user_settings)

    return UserSettingsResponse.model_validate(user_settings)

@router.put("/settings", response_model=UserSettingsResponse)
def update_user_settings(
    data: UserSettingsUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update RAG parameters, Ollama model, and theme preferences."""
    user_settings = db.query(UserSettings).filter(UserSettings.user_id == current_user.id).first()
    if not user_settings:
        user_settings = UserSettings(user_id=current_user.id)
        db.add(user_settings)

    if data.ollama_url is not None:
        user_settings.ollama_url = data.ollama_url.strip()
    if data.ollama_model is not None:
        user_settings.ollama_model = data.ollama_model.strip()
    if data.top_k is not None:
        user_settings.top_k = max(1, min(data.top_k, 20))
    if data.similarity_threshold is not None:
        user_settings.similarity_threshold = max(0.0, min(data.similarity_threshold, 1.0))
    if data.chunk_size is not None:
        user_settings.chunk_size = max(200, min(data.chunk_size, 4000))
    if data.chunk_overlap is not None:
        user_settings.chunk_overlap = max(0, min(data.chunk_overlap, 500))
    if data.theme is not None:
        user_settings.theme = data.theme

    db.commit()
    db.refresh(user_settings)
    return UserSettingsResponse.model_validate(user_settings)
