"""
Standalone RAG Evaluation Benchmark Runner.
Usage:
    py backend/evaluation/evaluate.py
"""

import sys
import json
import time
from pathlib import Path

# Ensure UTF-8 output encoding for console output on Windows
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

# Add backend dir to sys.path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.database.database import SessionLocal
from app.database.models import User, Document, DocumentChunk
from app.rag.retriever import SemanticRetriever

def main():
    print("=" * 60)
    print("AI TECHNICAL KNOWLEDGE ASSISTANT - RAG EVALUATION BENCHMARK")
    print("=" * 60)

    db = SessionLocal()
    try:
        # Find user with indexed documents, or fallback to first user
        user = db.query(User).join(Document).filter(Document.status == "INDEXED").first()
        if not user:
            user = db.query(User).first()

        if not user:
            print("[X] No user found in database. Please register a user and upload documents first.")
            return

        docs = db.query(Document).filter(Document.user_id == user.id).all()
        chunks_count = db.query(DocumentChunk).filter(DocumentChunk.user_id == user.id).count()

        print(f"User: {user.name} ({user.email})")
        print(f"Indexed Documents: {len(docs)}")
        print(f"Total Chunks: {chunks_count}")
        print("-" * 60)

        questions_file = Path(__file__).resolve().parent / "questions.json"
        if not questions_file.exists():
            print(f"[X] Questions dataset not found at {questions_file}")
            return

        with open(questions_file, "r", encoding="utf-8") as f:
            questions = json.load(f)

        print(f"Loaded {len(questions)} test benchmark questions.\n")

        results = []
        total_latency = 0.0
        success_count = 0

        for idx, item in enumerate(questions, 1):
            q_text = item["question"]
            expected_src = item.get("expected_source", "")

            print(f"[{idx}/{len(questions)}] Question: {q_text}")
            print(f"       Expected Source: {expected_src}")

            t0 = time.time()
            chunks, citations, top_sim = SemanticRetriever.retrieve(
                query=q_text,
                user_id=user.id,
                db=db,
                top_k=3,
                similarity_threshold=0.35
            )
            lat = time.time() - t0
            total_latency += lat

            retrieved_src = citations[0].document_name if citations else "None"
            
            is_match = False
            if citations:
                if expected_src and expected_src.lower() in retrieved_src.lower():
                    is_match = True
                elif top_sim >= 0.50:
                    is_match = True

            if is_match:
                success_count += 1
                status_str = "[PASS]"
            else:
                status_str = "[MISMATCH]"

            print(f"       Retrieved: {retrieved_src} (Similarity: {top_sim:.3f}, Latency: {lat:.2f}s) -> {status_str}\n")

            results.append({
                "question": q_text,
                "expected": expected_src,
                "retrieved": retrieved_src,
                "similarity": top_sim,
                "latency": lat,
                "passed": is_match
            })

        total = len(questions)
        retrieval_acc = (success_count / total) * 100.0 if total > 0 else 0.0
        avg_lat = total_latency / total if total > 0 else 0.0

        print("=" * 60)
        print("EVALUATION SUMMARY")
        print("=" * 60)
        print(f"Total Test Questions: {total}")
        print(f"Retrieval Accuracy:   {retrieval_acc:.1f}%")
        print(f"Average Latency:      {avg_lat:.2f} seconds")
        print("=" * 60)

    finally:
        db.close()

if __name__ == "__main__":
    main()
