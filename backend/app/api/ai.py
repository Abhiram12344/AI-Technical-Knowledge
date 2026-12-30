import logging
from typing import List, Dict
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.dependencies import get_db, get_current_user
from app.database.models import User, UserSettings
from app.schemas.settings import (
    UserSettingsResponse,
    UserSettingsUpdate,
    AIStatusResponse,
    ProviderStatus,
)
from app.rag.llm_providers import (
    OllamaProvider,
    GeminiProvider,
    SUPPORTED_GEMINI_MODELS,
    SUPPORTED_OLLAMA_MODELS,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ai", tags=["AI"])

ollama_provider = OllamaProvider()
gemini_provider = GeminiProvider()

@router.get("/status", response_model=AIStatusResponse)
def get_ai_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Check both local Ollama and Google Gemini provider connectivity and model availability."""
    user_settings = db.query(UserSettings).filter(UserSettings.user_id == current_user.id).first()
    active_provider = (
        user_settings.llm_provider
        if user_settings and user_settings.llm_provider
        else (settings.LLM_PROVIDER or "ollama")
    ).lower()

    ollama_url = user_settings.ollama_url if user_settings else settings.OLLAMA_BASE_URL
    current_ollama_model = user_settings.ollama_model if user_settings else settings.OLLAMA_MODEL
    current_gemini_model = (
        user_settings.gemini_model
        if user_settings and user_settings.gemini_model
        else (settings.GEMINI_MODEL or "gemini-1.5-flash")
    )

    # 1. Check Ollama Health
    ollama_health = ollama_provider.check_health(base_url=ollama_url, model_name=current_ollama_model)

    # 2. Check Gemini Health
    gemini_health = gemini_provider.check_health(model_name=current_gemini_model)

    providers_dict = {
        "ollama": ProviderStatus(
            connected=ollama_health["connected"],
            status_text=ollama_health["status_text"],
            model=ollama_health["model"],
            available_models=ollama_health["available_models"],
            error=ollama_health.get("error"),
        ),
        "gemini": ProviderStatus(
            connected=gemini_health["connected"],
            status_text=gemini_health["status_text"],
            model=gemini_health["model"],
            available_models=gemini_health["available_models"],
            error=gemini_health.get("error"),
        ),
    }

    # Derive overall connected flag based on the active provider
    if active_provider == "gemini":
        overall_connected = gemini_health["connected"]
        overall_status_text = gemini_health["status_text"]
        overall_error = gemini_health.get("error")
        overall_current_model = gemini_health["model"]
        overall_available = gemini_health["available_models"]
    else:
        overall_connected = ollama_health["connected"]
        overall_status_text = ollama_health["status_text"]
        overall_error = ollama_health.get("error")
        overall_current_model = ollama_health["model"]
        overall_available = ollama_health["available_models"]

    return AIStatusResponse(
        active_provider=active_provider,
        connected=overall_connected,
        status_text=overall_status_text,
        ollama_url=ollama_url,
        current_model=overall_current_model,
        available_models=overall_available,
        gemini_available=gemini_health["connected"],
        gemini_model=current_gemini_model,
        providers=providers_dict,
        error=overall_error,
    )

@router.get("/settings", response_model=UserSettingsResponse)
def get_user_settings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get current user's RAG and AI settings."""
    user_settings = db.query(UserSettings).filter(UserSettings.user_id == current_user.id).first()
    if not user_settings:
        user_settings = UserSettings(
            user_id=current_user.id,
            llm_provider=settings.LLM_PROVIDER or "ollama",
            gemini_model=settings.GEMINI_MODEL or "gemini-1.5-flash",
        )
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
    """Update RAG parameters, LLM provider, Ollama/Gemini models, and theme preferences."""
    user_settings = db.query(UserSettings).filter(UserSettings.user_id == current_user.id).first()
    if not user_settings:
        user_settings = UserSettings(user_id=current_user.id)
        db.add(user_settings)

    if data.llm_provider is not None:
        user_settings.llm_provider = data.llm_provider.strip().lower()
    if data.ollama_url is not None:
        user_settings.ollama_url = data.ollama_url.strip()
    if data.ollama_model is not None:
        user_settings.ollama_model = data.ollama_model.strip()
    if data.gemini_model is not None:
        user_settings.gemini_model = data.gemini_model.strip()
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
