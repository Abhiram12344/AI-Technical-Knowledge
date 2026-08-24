import logging
import time
import requests
from typing import List, Dict, Any, Tuple, Optional
from app.core.config import settings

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
    """Local LLM generator using Ollama with distinct style personalities."""

    @staticmethod
    def build_prompt(
        question: str,
        chunks: List[Dict[str, Any]],
        style: str = "Technical"
    ) -> str:
        """Constructs a strictly grounded, style-specialized prompt for the local LLM."""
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
        """
        Queries Ollama /api/tags to find matching installed models.
        Returns (resolved_model_name_or_None, list_of_all_installed_models).
        """
        try:
            resp = requests.get(f"{url.rstrip('/')}/api/tags", timeout=2)
            if resp.status_code == 200:
                data = resp.json()
                installed = [m.get("name", "") for m in data.get("models", [])]
                if not installed:
                    return None, []

                # 1. Exact match
                if preferred_model in installed:
                    return preferred_model, installed

                # 2. Tag stem match (e.g. 'llama3.2' -> 'llama3.2:latest')
                pref_stem = preferred_model.split(":")[0].lower()
                for m in installed:
                    if m.split(":")[0].lower() == pref_stem:
                        return m, installed

                # 3. Substring / family match (e.g. 'llama3' -> 'llama3.2:latest')
                for m in installed:
                    if pref_stem in m.lower() or m.lower().startswith(pref_stem):
                        return m, installed

                # 4. Fallback to first available model installed in Ollama
                return installed[0], installed
        except Exception as e:
            logger.debug(f"Ollama tags lookup failed at {url}: {e}")
            return None, []
        return None, []

    @classmethod
    def generate_answer(
        cls,
        question: str,
        chunks: List[Dict[str, Any]],
        style: str = "Technical",
        ollama_url: str = None,
        model_name: str = None
    ) -> Tuple[str, float, str]:
        """
        Sends grounded prompt to local Ollama instance with style-specific parameters.
        Dynamically auto-resolves installed models to prevent 404 model errors.
        Returns:
            Tuple of (answer_text, latency_seconds, actual_model_used)
        """
        url = ollama_url or settings.OLLAMA_BASE_URL
        preferred_model = model_name or settings.OLLAMA_MODEL
        style_key = style if style in STYLE_CONFIGS else "Technical"
        style_config = STYLE_CONFIGS[style_key]

        prompt = cls.build_prompt(question, chunks, style_key)
        start_time = time.time()

        # Resolve installed model from Ollama
        resolved_model, installed_models = cls.resolve_installed_model(url, preferred_model)
        target_model = resolved_model or preferred_model

        try:
            response = requests.post(
                f"{url.rstrip('/')}/api/generate",
                json={
                    "model": target_model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": style_config["temperature"],
                        "top_p": 0.9,
                    }
                },
                timeout=settings.OLLAMA_TIMEOUT_SECONDS
            )

            latency = round(time.time() - start_time, 2)

            if response.status_code == 200:
                result = response.json()
                answer = result.get("response", "").strip()
                return answer, latency, target_model
            else:
                logger.warning(
                    f"Ollama request for model '{target_model}' returned status {response.status_code}: {response.text}"
                )
                # If target model failed and we have other models installed, retry with fallback
                if installed_models and installed_models[0] != target_model:
                    fallback_model = installed_models[0]
                    logger.info(f"Retrying Ollama generation with fallback model '{fallback_model}'...")
                    retry_resp = requests.post(
                        f"{url.rstrip('/')}/api/generate",
                        json={
                            "model": fallback_model,
                            "prompt": prompt,
                            "stream": False,
                            "options": {
                                "temperature": style_config["temperature"],
                                "top_p": 0.9
                            }
                        },
                        timeout=settings.OLLAMA_TIMEOUT_SECONDS
                    )
                    latency = round(time.time() - start_time, 2)
                    if retry_resp.status_code == 200:
                        ans = retry_resp.json().get("response", "").strip()
                        return ans, latency, fallback_model

                return cls._fallback_grounded_summary(question, chunks, latency, is_offline=True)

        except Exception as e:
            latency = round(time.time() - start_time, 2)
            logger.info(f"Ollama connection attempt notice: {e}. Generating local grounded summary.")
            return cls._fallback_grounded_summary(question, chunks, latency, is_offline=True)

    @staticmethod
    def _fallback_grounded_summary(
        question: str,
        chunks: List[Dict[str, Any]],
        latency: float,
        is_offline: bool = False
    ) -> Tuple[str, float, str]:
        """
        Generates a direct extractive summary from retrieved chunks when Ollama is offline.
        Ensures the application remains fully functional for document search & exploration.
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
                "To enable full generative synthesis, run `ollama serve` and `ollama run llama3.2`."
            )

        # Build clean extractive summary from the top matching technical passages
        answer = (
            f"### Grounded Response from {doc_title} (Page {page_num})\n\n"
            f"{top_chunk.get('content', '').strip()}\n"
        )

        if len(chunks) > 1:
            answer += "\n\n**Additional Relevant Excerpt:**\n"
            answer += f"> {chunks[1].get('content', '').strip()[:300]}...\n"

        answer += offline_notice
        return answer, latency, "Local Extractive Fallback"
