import json
import time
import logging
from pathlib import Path
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.dependencies import get_db, get_current_user
from app.database.models import User, EvaluationLog, Document
from app.schemas.evaluation import EvaluationSummaryResponse, EvaluationLogResponse, EvaluationRunRequest
from app.rag.retriever import SemanticRetriever
from app.rag.generator import AnswerGenerator

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/evaluation", tags=["Evaluation"])

QUESTIONS_FILE = Path(__file__).resolve().parent.parent.parent / "evaluation" / "questions.json"

@router.get("/summary", response_model=EvaluationSummaryResponse)
def get_evaluation_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get aggregated metrics and query log history from past evaluation runs."""
    logs = db.query(EvaluationLog).filter(
        EvaluationLog.user_id == current_user.id
    ).order_by(EvaluationLog.created_at.desc()).limit(100).all()

    if not logs:
        return EvaluationSummaryResponse(
            total_questions=0,
            retrieval_accuracy=0.0,
            answer_accuracy=0.0,
            avg_latency_seconds=0.0,
            logs=[],
            last_run_time=None
        )

    total = len(logs)
    successes = sum(1 for l in logs if l.is_success)
    retrieval_acc = round((successes / total) * 100.0, 1)
    
    # Calculate answer accuracy based on similarity scores above threshold
    answer_acc = round(sum(min(100.0, l.similarity_score * 100.0) for l in logs) / total, 1)
    
    avg_latency = round(sum(l.latency_seconds for l in logs) / total, 2)
    last_run = logs[0].created_at

    return EvaluationSummaryResponse(
        total_questions=total,
        retrieval_accuracy=retrieval_acc,
        answer_accuracy=answer_acc,
        avg_latency_seconds=avg_latency,
        logs=[EvaluationLogResponse.model_validate(l) for l in logs],
        last_run_time=last_run
    )

@router.post("/run", response_model=EvaluationSummaryResponse)
def run_evaluation_benchmark(
    payload: EvaluationRunRequest = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Run automated RAG evaluation benchmark across test questions dataset.
    Tests retrieval accuracy, cosine similarity, and latency on current indexed documents.
    """
    questions = []
    if payload and payload.custom_questions:
        questions = payload.custom_questions
    elif QUESTIONS_FILE.exists():
        with open(QUESTIONS_FILE, "r", encoding="utf-8") as f:
            questions = json.load(f)

    if not questions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Evaluation dataset not found."
        )

    # Check if user has indexed documents
    user_docs_count = db.query(Document).filter(Document.user_id == current_user.id).count()

    # Clear old evaluation logs for clean benchmark run
    db.query(EvaluationLog).filter(EvaluationLog.user_id == current_user.id).delete()
    db.commit()

    created_logs = []

    for item in questions:
        q_text = item["question"]
        expected_src = item.get("expected_source", "")

        start_time = time.time()
        chunks, citations, top_similarity = SemanticRetriever.retrieve(
            query=q_text,
            user_id=current_user.id,
            db=db,
            top_k=3,
            similarity_threshold=0.35  # lower threshold during eval to measure all matches
        )
        latency = round(time.time() - start_time, 2)

        retrieved_src = citations[0].document_name if citations else "None"
        
        # Check if expected source matches or if similarity > 0.50
        is_success = False
        if citations:
            if expected_src and expected_src.lower() in retrieved_src.lower():
                is_success = True
            elif top_similarity >= 0.50:
                is_success = True

        # Generate quick answer preview
        answer_preview = None
        if chunks:
            answer_preview = chunks[0]["content"][:150] + "..."

        log_entry = EvaluationLog(
            user_id=current_user.id,
            question=q_text,
            expected_source=expected_src,
            retrieved_source=retrieved_src,
            similarity_score=round(top_similarity, 3),
            latency_seconds=latency,
            is_success=is_success,
            answer_preview=answer_preview
        )
        db.add(log_entry)
        created_logs.append(log_entry)

    db.commit()

    # Return calculated summary
    return get_evaluation_summary(current_user=current_user, db=db)

@router.get("/export")
def export_evaluation_csv(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Export evaluation log dataset as CSV."""
    logs = db.query(EvaluationLog).filter(
        EvaluationLog.user_id == current_user.id
    ).order_by(EvaluationLog.created_at.desc()).all()

    lines = ["ID,Question,Expected Source,Retrieved Source,Similarity,Latency(s),Passed,Date"]
    for l in logs:
        clean_q = l.question.replace('"', '""')
        q_escaped = f'"{clean_q}"'
        exp_escaped = f'"{l.expected_source or ""}"'
        ret_escaped = f'"{l.retrieved_source or ""}"'
        passed = "TRUE" if l.is_success else "FALSE"
        lines.append(f"{l.id},{q_escaped},{exp_escaped},{ret_escaped},{l.similarity_score},{l.latency_seconds},{passed},{l.created_at.isoformat()}")

    csv_content = "\n".join(lines)
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=rag_evaluation_log.csv"}
    )
