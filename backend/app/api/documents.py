import os
import shutil
import logging
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, BackgroundTasks, status
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.dependencies import get_db, get_current_user
from app.database.models import User, Document, DocumentChunk, DocumentStatus, UserSettings
from app.schemas.document import (
    DocumentResponse, DocumentDetailResponse, DocumentChunkResponse, DocumentUploadResponse
)
from app.rag.loader import DocumentLoader
from app.rag.chunker import PageAwareChunker
from app.rag.embeddings import embedding_service
from app.rag.vector_store import UserVectorStore

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents", tags=["Documents"])

def process_document_pipeline(document_id: int, user_id: int, db: Session):
    """
    Complete end-to-end document processing pipeline:
    1. PyMuPDF Text Extraction
    2. Page-Aware Chunking
    3. Local Embedding Generation
    4. FAISS Indexing
    """
    doc = db.query(Document).filter(Document.id == document_id, Document.user_id == user_id).first()
    if not doc:
        return

    try:
        # Step 1: Extract Text
        doc.status = DocumentStatus.EXTRACTING
        doc.status_progress = 25
        doc.status_message = "Extracting text from PDF..."
        db.commit()

        extracted = DocumentLoader.load_pdf(doc.file_path)
        doc.page_count = extracted["page_count"]
        doc.file_size = extracted["file_size"]
        db.commit()

        # Step 2: Page-Aware Chunking
        doc.status = DocumentStatus.CHUNKING
        doc.status_progress = 50
        doc.status_message = f"Creating page-aware chunks from {doc.page_count} pages..."
        db.commit()

        # Get user settings for chunk size & overlap
        user_settings = db.query(UserSettings).filter(UserSettings.user_id == user_id).first()
        chunk_size = user_settings.chunk_size if user_settings else settings.DEFAULT_CHUNK_SIZE
        chunk_overlap = user_settings.chunk_overlap if user_settings else settings.DEFAULT_CHUNK_OVERLAP

        chunker = PageAwareChunker(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        chunk_dicts = chunker.chunk_document(
            pages=extracted["pages"],
            document_id=doc.id,
            user_id=user_id
        )

        if not chunk_dicts:
            raise ValueError("No readable text found in document. Please ensure PDF contains searchable text.")

        # Step 3: Embeddings Generation
        doc.status = DocumentStatus.EMBEDDING
        doc.status_progress = 75
        doc.status_message = f"Generating 384-dim dense embeddings for {len(chunk_dicts)} chunks..."
        db.commit()

        texts = [c["content"] for c in chunk_dicts]
        embeddings = embedding_service.embed_documents(texts)

        # Step 4: FAISS Vector Indexing
        doc.status_progress = 90
        doc.status_message = "Building isolated FAISS vector index..."
        db.commit()

        # Delete any prior chunks from DB & FAISS if re-indexing
        db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).delete()
        vector_store = UserVectorStore(user_id)
        vector_store.delete_document_chunks(doc.id)

        # Add to DB
        created_chunks = []
        for idx, c in enumerate(chunk_dicts):
            db_chunk = DocumentChunk(
                document_id=doc.id,
                user_id=user_id,
                page_number=c["page_number"],
                chunk_index=c["chunk_index"],
                content=c["content"],
                token_count=c["token_count"],
                embedding_id=idx
            )
            db.add(db_chunk)
            created_chunks.append(db_chunk)

        db.commit()

        # Add to FAISS Vector Store
        vector_store.add_chunks(chunk_dicts, embeddings)

        # Step 5: Mark INDEXED
        doc.chunk_count = len(chunk_dicts)
        doc.status = DocumentStatus.INDEXED
        doc.status_progress = 100
        doc.status_message = "Document successfully indexed and ready for AI queries."
        doc.error_message = None
        db.commit()
        logger.info(f"Successfully indexed document {doc.id} ({doc.filename}) for user {user_id}.")

    except Exception as e:
        logger.exception(f"Document processing failed for doc {document_id}: {e}")
        doc.status = DocumentStatus.FAILED
        doc.status_progress = 0
        doc.status_message = "Processing failed."
        doc.error_message = str(e)
        db.commit()

@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Upload a PDF technical document and initiate processing."""
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file format. Only PDF documents are supported."
        )

    # Save to user storage directory
    user_docs_dir = settings.user_docs_path(current_user.id)
    safe_filename = Path(file.filename).name
    destination_path = user_docs_dir / safe_filename

    # Ensure unique filename if duplicate
    base_name = destination_path.stem
    ext = destination_path.suffix
    counter = 1
    while destination_path.exists():
        destination_path = user_docs_dir / f"{base_name}_{counter}{ext}"
        counter += 1

    try:
        with open(destination_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save file: {str(e)}"
        )

    file_size = destination_path.stat().st_size
    max_size = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if file_size > max_size:
        destination_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB}MB."
        )

    # Create Document record
    new_doc = Document(
        user_id=current_user.id,
        filename=safe_filename,
        file_path=str(destination_path),
        file_size=file_size,
        status=DocumentStatus.PENDING,
        status_progress=10,
        status_message="Document uploaded. Starting pipeline..."
    )
    db.add(new_doc)
    db.commit()
    db.refresh(new_doc)

    # Process synchronously so user sees immediate indexed status or progress
    process_document_pipeline(new_doc.id, current_user.id, db)
    db.refresh(new_doc)

    return DocumentUploadResponse(
        message="Document uploaded and processed successfully.",
        document=DocumentResponse.model_validate(new_doc)
    )

@router.get("", response_model=List[DocumentResponse])
def list_documents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List all documents owned by current user."""
    docs = db.query(Document).filter(Document.user_id == current_user.id).order_by(Document.created_at.desc()).all()
    return [DocumentResponse.model_validate(d) for d in docs]

@router.get("/{document_id}", response_model=DocumentDetailResponse)
def get_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get document details and all chunk records for inspection."""
    doc = db.query(Document).filter(Document.id == document_id, Document.user_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    chunks = db.query(DocumentChunk).filter(
        DocumentChunk.document_id == document_id,
        DocumentChunk.user_id == current_user.id
    ).order_by(DocumentChunk.chunk_index.asc()).all()

    resp = DocumentDetailResponse.model_validate(doc)
    resp.chunks = [DocumentChunkResponse.model_validate(c) for c in chunks]
    return resp

@router.get("/{document_id}/chunks", response_model=List[DocumentChunkResponse])
def get_document_chunks(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve all indexed chunks for a document."""
    doc = db.query(Document).filter(Document.id == document_id, Document.user_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    chunks = db.query(DocumentChunk).filter(
        DocumentChunk.document_id == document_id,
        DocumentChunk.user_id == current_user.id
    ).order_by(DocumentChunk.chunk_index.asc()).all()

    return [DocumentChunkResponse.model_validate(c) for c in chunks]

@router.post("/{document_id}/reindex", response_model=DocumentResponse)
def reindex_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Re-run the full processing pipeline for a document."""
    doc = db.query(Document).filter(Document.id == document_id, Document.user_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    process_document_pipeline(doc.id, current_user.id, db)
    db.refresh(doc)
    return DocumentResponse.model_validate(doc)

@router.delete("/{document_id}")
def delete_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a document, its physical file, DB records, and FAISS vectors."""
    doc = db.query(Document).filter(Document.id == document_id, Document.user_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    # Remove from FAISS index
    try:
        vector_store = UserVectorStore(current_user.id)
        vector_store.delete_document_chunks(doc.id)
    except Exception as e:
        logger.error(f"Error removing doc {doc.id} from FAISS: {e}")

    # Remove file from disk
    try:
        file_path = Path(doc.file_path)
        if file_path.exists():
            file_path.unlink(missing_ok=True)
    except Exception as e:
        logger.error(f"Error deleting file {doc.file_path}: {e}")

    # Delete from DB (cascades to chunks)
    db.delete(doc)
    db.commit()

    return {"message": f"Document '{doc.filename}' deleted successfully."}
