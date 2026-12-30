import logging
import time
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.dependencies import get_db, get_current_user
from app.database.models import User, Conversation, Message, UserSettings
from app.schemas.chat import (
    ChatRequest, MessageResponse, ConversationSummary, ConversationDetail,
    MessageFeedbackRequest, SourceCitation
)
from app.rag.retriever import SemanticRetriever
from app.rag.generator import AnswerGenerator

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["Chat"])

@router.post("/ask", response_model=MessageResponse)
def ask_question(
    data: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    RAG Query Pipeline:
    1. Embed query & search user's isolated FAISS index
    2. Filter by document IDs and similarity threshold
    3. Send grounded context to local Ollama LLM
    4. Return grounded answer, precise source citations, and latency metrics
    """
    clean_question = data.question.strip()
    if not clean_question:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please enter a valid question."
        )

    # 1. Resolve or create Conversation
    conversation = None
    if data.conversation_id:
        conversation = db.query(Conversation).filter(
            Conversation.id == data.conversation_id,
            Conversation.user_id == current_user.id
        ).first()

    if not conversation:
        # Create new conversation titled by first question
        title = clean_question[:45] + ("..." if len(clean_question) > 45 else "")
        conversation = Conversation(
            user_id=current_user.id,
            title=title
        )
        db.add(conversation)
        db.commit()
        db.refresh(conversation)

    # 2. Save User Message
    user_msg = Message(
        conversation_id=conversation.id,
        role="user",
        content=clean_question,
        answer_style=data.answer_style
    )
    db.add(user_msg)
    db.commit()

    # 3. Get User RAG Settings & Active Provider
    user_settings = db.query(UserSettings).filter(UserSettings.user_id == current_user.id).first()
    top_k = data.top_k or (user_settings.top_k if user_settings else settings.DEFAULT_TOP_K)
    similarity_threshold = data.similarity_threshold or (
        user_settings.similarity_threshold if user_settings else settings.DEFAULT_SIMILARITY_THRESHOLD
    )

    # Provider & Model Resolution
    selected_provider = (
        data.provider
        or (user_settings.llm_provider if user_settings and user_settings.llm_provider else settings.LLM_PROVIDER)
        or "ollama"
    ).lower()

    if selected_provider == "gemini":
        target_model = (
            user_settings.gemini_model if user_settings and user_settings.gemini_model else settings.GEMINI_MODEL
        ) or "gemini-1.5-flash"
        ollama_url = None
    else:
        selected_provider = "ollama"
        target_model = (
            user_settings.ollama_model if user_settings and user_settings.ollama_model else settings.OLLAMA_MODEL
        ) or "llama3.2"
        ollama_url = user_settings.ollama_url if user_settings else settings.OLLAMA_BASE_URL

    # 4. Semantic Retrieval
    start_time = time.time()
    chunks, citations, top_similarity = SemanticRetriever.retrieve(
        query=clean_question,
        user_id=current_user.id,
        db=db,
        selected_document_ids=data.selected_document_ids,
        top_k=top_k,
        similarity_threshold=similarity_threshold
    )

    # 5. Hallucination Control & Generation
    if not chunks:
        # No chunks passed the similarity threshold
        latency = round(time.time() - start_time, 2)
        answer_text = (
            "No relevant information found.\n\n"
            "I couldn't find enough information in your uploaded documents to answer this question. "
            "Try asking something related to your knowledge base."
        )
        model_used = "Grounded Guardrail"
        sources_payload = []
    else:
        # Grounded generation with active LLM provider
        answer_text, latency, used_model_name = AnswerGenerator.generate_answer(
            question=clean_question,
            chunks=chunks,
            style=data.answer_style,
            ollama_url=ollama_url,
            model_name=target_model,
            provider=selected_provider,
            user_id=current_user.id
        )
        provider_display = "Google Gemini" if selected_provider == "gemini" else "Ollama"
        model_used = f"{used_model_name} ({provider_display})"
        sources_payload = [c.model_dump() for c in citations]

    # 6. Save Assistant Message
    assistant_msg = Message(
        conversation_id=conversation.id,
        role="assistant",
        content=answer_text,
        sources_json=sources_payload,
        latency_seconds=latency,
        retrieved_chunks_count=len(chunks),
        top_similarity=round(top_similarity, 3) if top_similarity > 0 else 0.0,
        model_name=model_used,
        answer_style=data.answer_style
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)

    return MessageResponse(
        id=assistant_msg.id,
        conversation_id=conversation.id,
        role="assistant",
        content=assistant_msg.content,
        sources=citations,
        latency_seconds=assistant_msg.latency_seconds,
        retrieved_chunks_count=assistant_msg.retrieved_chunks_count,
        top_similarity=assistant_msg.top_similarity,
        model_name=assistant_msg.model_name,
        answer_style=assistant_msg.answer_style,
        feedback=assistant_msg.feedback,
        created_at=assistant_msg.created_at
    )

@router.get("/history", response_model=List[ConversationSummary])
def get_chat_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List all past conversations for current user with O(1) aggregate SQL queries (no N+1)."""
    conversations = db.query(Conversation).filter(
        Conversation.user_id == current_user.id
    ).order_by(Conversation.updated_at.desc()).all()

    if not conversations:
        return []

    conv_ids = [c.id for c in conversations]

    # Single aggregate query for message counts and latest message id per conversation
    stats_rows = (
        db.query(
            Message.conversation_id,
            func.count(Message.id).label("msg_count"),
            func.max(Message.id).label("last_msg_id"),
        )
        .filter(Message.conversation_id.in_(conv_ids))
        .group_by(Message.conversation_id)
        .all()
    )

    counts_map = {row.conversation_id: row.msg_count for row in stats_rows}
    last_ids = [row.last_msg_id for row in stats_rows if row.last_msg_id is not None]

    last_messages_map = {}
    if last_ids:
        for msg in db.query(Message).filter(Message.id.in_(last_ids)).all():
            last_messages_map[msg.conversation_id] = msg.content

    summaries = []
    for conv in conversations:
        last_content = last_messages_map.get(conv.id)
        preview = (
            last_content[:100] + ("..." if len(last_content) > 100 else "")
            if last_content
            else None
        )
        summaries.append(ConversationSummary(
            id=conv.id,
            title=conv.title,
            message_count=counts_map.get(conv.id, 0),
            last_message_preview=preview,
            created_at=conv.created_at,
            updated_at=conv.updated_at
        ))

    return summaries

@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve full message history of a specific conversation."""
    conv = db.query(Conversation).filter(
        Conversation.id == conversation_id,
        Conversation.user_id == current_user.id
    ).first()

    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    messages = db.query(Message).filter(
        Message.conversation_id == conversation_id
    ).order_by(Message.created_at.asc()).all()

    msg_responses = []
    for m in messages:
        citations = []
        if m.sources_json:
            for s in m.sources_json:
                citations.append(SourceCitation(**s))

        msg_responses.append(MessageResponse(
            id=m.id,
            conversation_id=m.conversation_id,
            role=m.role,
            content=m.content,
            sources=citations,
            latency_seconds=m.latency_seconds,
            retrieved_chunks_count=m.retrieved_chunks_count or 0,
            top_similarity=m.top_similarity,
            model_name=m.model_name or "Local LLM",
            answer_style=m.answer_style or "Technical",
            feedback=m.feedback,
            created_at=m.created_at
        ))

    return ConversationDetail(
        id=conv.id,
        title=conv.title,
        messages=msg_responses,
        created_at=conv.created_at,
        updated_at=conv.updated_at
    )

@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a conversation and its messages."""
    conv = db.query(Conversation).filter(
        Conversation.id == conversation_id,
        Conversation.user_id == current_user.id
    ).first()

    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    db.delete(conv)
    db.commit()
    return {"message": "Conversation deleted successfully."}

@router.post("/messages/{message_id}/feedback")
def set_message_feedback(
    message_id: int,
    data: MessageFeedbackRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Submit thumbs up/down feedback for an AI response."""
    msg = db.query(Message).join(Conversation).filter(
        Message.id == message_id,
        Conversation.user_id == current_user.id
    ).first()

    if not msg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found.")

    msg.feedback = data.feedback
    db.commit()
    return {"message": "Feedback recorded."}
