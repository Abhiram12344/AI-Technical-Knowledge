from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, ConfigDict

class EvaluationLogResponse(BaseModel):
    id: int
    question: str
    expected_source: Optional[str] = None
    retrieved_source: Optional[str] = None
    similarity_score: float
    latency_seconds: float
    is_success: bool
    answer_preview: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class EvaluationSummaryResponse(BaseModel):
    total_questions: int
    retrieval_accuracy: float  # Percentage (e.g. 92.0)
    answer_accuracy: float     # Percentage (e.g. 88.0)
    avg_latency_seconds: float # e.g. 1.84
    logs: List[EvaluationLogResponse] = []
    last_run_time: Optional[datetime] = None

class EvaluationRunRequest(BaseModel):
    test_suite: str = "default"
    custom_questions: Optional[List[dict]] = None
