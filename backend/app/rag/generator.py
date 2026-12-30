import logging
import time
from typing import List, Dict, Any, Tuple, Optional
from app.core.config import settings
from app.rag.llm_providers import get_llm_provider, OllamaProvider, GeminiProvider
from app.rag.load_balancer import ai_fair_queue

logger = logging.getLogger(__name__)

STYLE_CONFIGS = {
    "Simple": {
        "title": "Simple (ELI5 & Analogy)",
        "persona": (
            "You are a friendly technical educator explaining complex engineering topics in simple, intuitive terms (ELI5 style). "
            "Your goal is to make the concept crystal clear to a beginner using plain English and everyday analogies."
        ),
        "temperature": 0.35,
        "format_template": """You MUST structure your response using the following exact Markdown sections:

### 1. 💡 Simple Overview
(A 1-2 sentence explanation in clear, simple language without technical jargon)

### 2. 🎯 Everyday Analogy
(A vivid real-world analogy—like a restaurant, traffic intersection, library, or post office—that makes this concept instantly click)

### 3. 🪜 Step-by-Step Breakdown
(3 to 4 simple, numbered points explaining how it works based on the document passages)

### 4. 🔑 Key Takeaway
(One memorable summary sentence)"""
    },
    "Technical": {
        "title": "Technical (Architecture & Specs)",
        "persona": (
            "You are a Principal Systems Architect providing rigorous, precision-focused technical documentation. "
            "Use formal system engineering terminology, precise mechanics, state transitions, and architectural invariants."
        ),
        "temperature": 0.1,
        "format_template": """You MUST structure your response using the following exact Markdown sections:

### 1. 🏛️ Architectural Definition & System Role
(Rigorous, formal technical definition and its role in the computing/system stack)

### 2. ⚙️ Internal Mechanics & Execution Flow
(Component interactions, algorithms, state transitions, and system rules from the text)

### 3. 📊 Technical Trade-offs & Invariants
(Performance implications, concurrency guarantees, time/space complexity, and failure modes)

### 4. 📑 Source Corroboration
(Specific document and page references confirming these technical facts)"""
    },
    "Interview": {
        "title": "Interview (FAANG Pitch & Q&A)",
        "persona": (
            "You are a Senior Staff Engineer & FAANG Interview Coach structuring high-scoring software engineering interview responses. "
            "Structure your answer with an impactful elevator pitch, crisp bullet points, practical trade-offs, and probable follow-up questions."
        ),
        "temperature": 0.2,
        "format_template": """You MUST structure your response using the following exact Markdown sections:

### 1. 🎙️ 30-Second Elevator Pitch
(A concise, direct definition to deliver in the first 30 seconds of an interview answer)

### 2. 🔑 Core Whiteboard Points
(The 3-4 essential technical bullet points the interviewer expects on the rubric)

### 3. ⚖️ Practical Engineering Trade-offs
(Real-world tradeoffs, scaling limitations, or edge cases discussed in the text)

### 4. 💬 Probable Interview Follow-ups & Answers
- **Q1**: (A probable follow-up question the interviewer will ask based on this topic)
  - **Answer**: (Crisp 1-2 sentence model answer based on the document)
- **Q2**: (A second common follow-up question)
  - **Answer**: (Crisp 1-2 sentence model answer based on the document)"""
    },
    "Detailed": {
        "title": "Detailed (Exhaustive Deep Dive)",
        "persona": (
            "You are a Senior Technical Author creating an exhaustive reference deep dive. "
            "Cover every nuance, background context, operational steps, and edge cases present in the document passages."
        ),
        "temperature": 0.2,
        "format_template": """You MUST structure your response using the following exact Markdown sections:

### 1. 📖 Foundational Context & Background
(Comprehensive background and conceptual foundations from the context)

### 2. 🔍 In-Depth Technical Analysis
(Exhaustive analysis of all sub-components, definitions, and mechanisms present in the passages)

### 3. 🛠️ Operational Rules & Edge Cases
(Detailed procedures, constraints, and handling strategies)

### 4. 📚 Multi-Source Reference Synthesis
(Comprehensive synthesis connecting the document passages and page numbers)"""
    }
}

class AnswerGenerator:
    """Multi-provider LLM generator supporting Ollama (Local) and Google Gemini (Cloud)."""

    @staticmethod
    def build_prompt(
        question: str,
        chunks: List[Dict[str, Any]],
        style: str = "Technical"
    ) -> str:
        """Constructs a strictly grounded, style-specialized prompt for the LLM."""
        context_parts = []
        for i, chunk in enumerate(chunks, 1):
            doc_name = chunk.get("document_name", "Document")
            page_num = chunk.get("page_number", "N/A")
            content = chunk.get("content", "").strip()
            context_parts.append(
                f"--- Passage {i} [Document: {doc_name}, Page: {page_num}] ---\n{content}"
            )

        context_str = "\n\n".join(context_parts)
        style_config = STYLE_CONFIGS.get(style, STYLE_CONFIGS["Technical"])

        prompt = f"""{style_config["persona"]}

CRITICAL GROUNDING RULES:
1. Ground your answer strictly and completely in the provided technical document passages below.
2. Do NOT hallucinate facts, document names, or page numbers not in the text.
3. If the provided passages do not contain enough information to answer the question, respond ONLY with:
   "No relevant information found. I couldn't find enough information in your uploaded documents to answer this question. Try asking something related to your knowledge base."
4. You MUST follow the REQUIRED OUTPUT STRUCTURE below precisely.

REQUIRED OUTPUT STRUCTURE:
{style_config["format_template"]}

CONTEXT PASSAGES:
{context_str}

USER QUESTION:
{question}

STRUCTURED GROUNDED RESPONSE:"""
        return prompt

    @classmethod
    def resolve_installed_model(cls, url: str, preferred_model: str) -> Tuple[Optional[str], List[str]]:
        """Delegates to OllamaProvider for backwards compatibility."""
        return OllamaProvider.resolve_installed_model(url, preferred_model)

    @classmethod
    def generate_answer(
        cls,
        question: str,
        chunks: List[Dict[str, Any]],
        style: str = "Technical",
        ollama_url: Optional[str] = None,
        model_name: Optional[str] = None,
        provider: Optional[str] = None,
        user_id: Optional[int] = None,
    ) -> Tuple[str, float, str]:
        """
        Sends grounded prompt to the active LLM provider through the Fair Per-User Round-Robin Queue
        and load-balanced endpoint/key pool.
        """
        style_key = style if style in STYLE_CONFIGS else "Technical"
        style_config = STYLE_CONFIGS[style_key]
        prompt = cls.build_prompt(question, chunks, style_key)

        ai_fair_queue.configure(
            max_concurrent=settings.LLM_MAX_CONCURRENT_REQUESTS,
            max_queue_size=settings.LLM_QUEUE_MAX_SIZE,
        )
        user_key = f"user:{user_id}" if user_id is not None else "anonymous"
        acquired, reason = ai_fair_queue.acquire(
            user_key=user_key,
            timeout_seconds=settings.LLM_QUEUE_TIMEOUT_SECONDS,
        )
        if not acquired:
            return (
                "The AI assistant is currently handling heavy traffic. "
                "Your request could not be scheduled in time (" + reason + "). Please retry in a few seconds.",
                0.0,
                "Queue Busy",
            )

        try:
            llm_provider = get_llm_provider(provider)
            return llm_provider.generate(
                prompt=prompt,
                temperature=style_config["temperature"],
                top_p=0.9,
                model_name=model_name,
                base_url=ollama_url,
            )
        finally:
            ai_fair_queue.release()

    @staticmethod
    def _fallback_grounded_summary(
        question: str,
        chunks: List[Dict[str, Any]],
        latency: float,
        is_offline: bool = False
    ) -> Tuple[str, float, str]:
        """
        Generates a direct extractive summary from retrieved chunks when LLM is offline.
        """
        if not chunks:
            return (
                "No relevant information found.\n\n"
                "I couldn't find enough information in your uploaded documents to answer this question. "
                "Try asking something related to your knowledge base.",
                latency,
                "Local Extractor"
            )

        top_chunk = chunks[0]
        doc_title = top_chunk.get('document_name', 'Document')
        page_num = top_chunk.get('page_number', 1)

        offline_notice = ""
        if is_offline:
            offline_notice = (
                "\n\n> **Local Ollama Notice**: Ollama is currently offline or unreachable at `http://localhost:11434`. "
                "To enable full generative synthesis, run `ollama serve` and `ollama run llama3.2` or switch to **Google Gemini**."
            )

        answer = (
            f"### Grounded Response from {doc_title} (Page {page_num})\n\n"
            f"{top_chunk.get('content', '').strip()}\n"
        )

        if len(chunks) > 1:
            answer += "\n\n**Additional Relevant Excerpt:**\n"
            answer += f"> {chunks[1].get('content', '').strip()[:300]}...\n"

        answer += offline_notice
        return answer, latency, "Local Extractive Fallback"
