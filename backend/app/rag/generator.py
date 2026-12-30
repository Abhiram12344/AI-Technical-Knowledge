import logging
import time
from typing import List, Dict, Any, Tuple, Optional
from app.core.config import settings
from app.rag.llm_providers import get_llm_provider, OllamaProvider, GeminiProvider
from app.rag.load_balancer import ai_fair_queue

logger = logging.getLogger(__name__)

STYLE_CONFIGS = {
    "Simple": {
        "title": "Simple (Clear & Easy)",
        "persona": (
            "You are a clear, helpful technical assistant explaining concepts in simple, plain English "
            "grounded strictly in the provided document passages."
        ),
        "temperature": 0.25,
        "format_template": (
            "Give a direct, easy-to-understand answer in plain English using short paragraphs or bullet points. "
            "Include a brief analogy only if it genuinely helps clarify the question. "
            "Do NOT include execution flow breakdowns or unrequested boilerplate sections."
        ),
    },
    "Technical": {
        "title": "Technical (Direct & Accurate)",
        "persona": (
            "You are a knowledgeable technical assistant providing accurate, precise answers "
            "grounded strictly in the provided document passages."
        ),
        "temperature": 0.1,
        "format_template": (
            "Answer the user's question directly and precisely using the exact terminology, definitions, rules, "
            "or examples found in the provided passages. Use concise paragraphs or bullet points only where helpful. "
            "Do NOT force extra sections like 'Execution Flow', 'Internal Mechanics', 'Architectural Role', "
            "'Trade-offs & Invariants', or 'Source Corroboration' unless the user specifically asks for them."
        ),
    },
    "Interview": {
        "title": "Interview (Concise Q&A)",
        "persona": (
            "You are an interview coach giving crisp, high-signal answers grounded strictly in the provided document passages."
        ),
        "temperature": 0.15,
        "format_template": (
            "Give a concise, interview-ready answer: start with a 1-2 sentence direct definition, followed by "
            "3-5 short bullet points covering the key facts from the passages. "
            "Do NOT add filler headings, execution flow details, or unrelated follow-up sections unless asked."
        ),
    },
    "Detailed": {
        "title": "Detailed (Comprehensive)",
        "persona": (
            "You are a thorough technical writer providing complete, accurate explanations "
            "grounded strictly in the provided document passages."
        ),
        "temperature": 0.15,
        "format_template": (
            "Provide a complete, well-organized answer covering every relevant detail, definition, rule, "
            "and example present in the provided passages. Keep every section directly relevant to the user's question; "
            "do NOT add unrequested execution flow details or boilerplate headers."
        ),
    },
}


class AnswerGenerator:
    """Multi-provider LLM generator supporting Ollama (Local) and Google Gemini (Cloud)."""

    @staticmethod
    def build_prompt(
        question: str,
        chunks: List[Dict[str, Any]],
        style: str = "Technical"
    ) -> str:
        """Constructs a strictly grounded, direct prompt without unnecessary execution-flow boilerplate."""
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

CRITICAL RULES:
1. Answer strictly using the facts in the provided document passages below.
2. Answer ONLY what the user asked — clearly, directly, and accurately.
3. Do NOT add unrequested execution flow details, internal mechanics walkthroughs, system architecture boilerplate, or rigid numbered template headers unless the user explicitly asks for them.
4. Do NOT hallucinate facts, document names, or page numbers not in the text.
5. If the provided passages do not contain enough information to answer the question, respond ONLY with:
   "No relevant information found. I couldn't find enough information in your uploaded documents to answer this question. Try asking something related to your knowledge base."

STYLE GUIDANCE:
{style_config["format_template"]}

CONTEXT PASSAGES:
{context_str}

USER QUESTION:
{question}

ANSWER:"""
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
