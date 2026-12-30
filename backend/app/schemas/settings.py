from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, ConfigDict

class UserSettingsResponse(BaseModel):
    llm_provider: Optional[str] = "ollama"
    ollama_url: str
    ollama_model: str
    gemini_model: Optional[str] = "gemini-1.5-flash"
    top_k: int
    similarity_threshold: float
    chunk_size: int
    chunk_overlap: int
    theme: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

class UserSettingsUpdate(BaseModel):
    llm_provider: Optional[str] = None
    ollama_url: Optional[str] = None
    ollama_model: Optional[str] = None
    gemini_model: Optional[str] = None
    top_k: Optional[int] = None
    similarity_threshold: Optional[float] = None
    chunk_size: Optional[int] = None
    chunk_overlap: Optional[int] = None
    theme: Optional[str] = None

class ProviderStatus(BaseModel):
    connected: bool
    status_text: str
    model: str
    available_models: List[str] = []
    error: Optional[str] = None

class AIStatusResponse(BaseModel):
    active_provider: str = "ollama"
    connected: bool
    status_text: str
    ollama_url: str
    current_model: str
    available_models: List[str] = []
    gemini_available: bool = False
    gemini_model: str = "gemini-1.5-flash"
    providers: Dict[str, ProviderStatus] = {}
    error: Optional[str] = None
