from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, ConfigDict

class UserSettingsResponse(BaseModel):
    ollama_url: str
    ollama_model: str
    top_k: int
    similarity_threshold: float
    chunk_size: int
    chunk_overlap: int
    theme: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

class UserSettingsUpdate(BaseModel):
    ollama_url: Optional[str] = None
    ollama_model: Optional[str] = None
    top_k: Optional[int] = None
    similarity_threshold: Optional[float] = None
    chunk_size: Optional[int] = None
    chunk_overlap: Optional[int] = None
    theme: Optional[str] = None

class AIStatusResponse(BaseModel):
    connected: bool
    status_text: str
    ollama_url: str
    current_model: str
    available_models: List[str] = []
    error: Optional[str] = None
