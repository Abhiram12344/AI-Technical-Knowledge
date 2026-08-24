# AI Technical Knowledge Assistant 🧠

An enterprise-grade, full-stack **RAG-based technical document knowledge assistant** built with **zero-cost open-source AI infrastructure**. Upload technical notes, research papers, specifications, and books (e.g. Operating Systems, DBMS, Computer Networks, Machine Learning), extract page-by-page semantics, search with isolated local FAISS vector stores, and generate grounded answers using local open-source LLMs via **Ollama**.

---

## 🌟 Architecture Overview

```mermaid
graph TD
    User([Authenticated User]) -->|HTTPS / JWT| Frontend[React + Vite Frontend]
    Frontend -->|REST APIs| FastAPI[FastAPI Backend]

    subgraph Auth & Security
        FastAPI --> JWT[JWT Token Manager]
        JWT --> SQLite[(SQLite Database)]
        FastAPI --> UserIso[Tenant / User Isolation Layer]
    end

    subgraph Document Ingestion Pipeline
        FastAPI --> PDF[PyMuPDF Page Extractor]
        PDF --> Chunker[Page-Aware Text Chunker]
        Chunker --> Embeddings[SentenceTransformers all-MiniLM-L6-v2]
        Embeddings --> FAISS[(Isolated User FAISS Vector Store)]
    end

    subgraph Grounded RAG Query Pipeline
        Frontend -->|Natural Language Question| FastAPI
        FastAPI --> QEmbed[Query Embedding 384-dim]
        QEmbed --> FAISS
        FAISS -->|Top-K Matching Passages| Retriever[Cosine Similarity Threshold Filter]
        Retriever --> Prompt[Anti-Hallucination Grounded Prompt]
        Prompt --> Ollama[Local Ollama LLM Runtime]
        Ollama --> Answer[Grounded Answer + Page Source Citations]
        Answer --> Frontend
    end
```

---

## ✨ Features

- **🎨 Modern Developer Tool UI (Stitch Architecture)**:
  - Custom design tokens, typography (`Geist`, `Inter`, `JetBrains Mono`), dark/light themes, bento grid layout.
- **🔒 Secure Authentication & Strict User Isolation**:
  - JWT tokens with bcrypt password hashing.
  - Isolated FAISS vector store per user (`data/users/<user_id>/vector_store/`), guaranteeing cross-tenant privacy.
- **📄 Page-Aware PDF Ingestion Pipeline**:
  - Extracts text per page using PyMuPDF (`fitz`).
  - Preserves exact page numbers, metadata, and token counts.
- **⚡ Local Dense Vector Embeddings**:
  - 384-dimensional dense vectors using `sentence-transformers` (`all-MiniLM-L6-v2`) with zero API cost.
- **🛡️ Anti-Hallucination & Source Citations**:
  - Strict cosine similarity threshold gating.
  - Returns exact document name, page number, and similarity score chips.
  - Rejects out-of-scope questions with clear *"No relevant information found"* notice.
- **🎯 4 Configurable Answer Styles**:
  - `Simple`: Beginner-friendly analogies and step-by-step points.
  - `Technical`: In-depth formulas, system architectures, and terminology.
  - `Interview`: Concise, bulleted software engineering interview structure.
  - `Detailed`: Comprehensive explanations with examples.
- **📊 Real RAG Evaluation Benchmark**:
  - Integrated evaluation dataset (`questions.json`) across OS, DBMS, Networks, and ML.
  - Real-time precision, answer grounding, and latency metrics calculation + CSV export.
- **🦙 Configurable Local LLM (Ollama)**:
  - Support for `llama3`, `mistral`, `qwen2`, `gemma2`, `phi3`.
  - Automatic fallback when Ollama is offline with clear connection status badges.

---

## 🛠️ Tech Stack

| Layer | Technologies | Purpose |
| :--- | :--- | :--- |
| **Frontend** | React 18, Vite, Tailwind CSS, Lucide React, React Router | Modern, responsive developer UI |
| **Backend API** | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy | High-performance asynchronous REST API |
| **Database** | SQLite | Users, documents, chunk metadata, conversations, logs |
| **PDF Processing** | PyMuPDF (`fitz`) | Fast, page-aware text and layout extraction |
| **Embeddings** | `sentence-transformers` (`all-MiniLM-L6-v2`) | Local 384-dimensional dense vectorization |
| **Vector Database** | `FAISS` (`faiss-cpu`) | User-isolated Cosine Similarity vector index |
| **LLM Runtime** | `Ollama` | Local LLM inference (Meta Llama 3, Mistral, etc.) |

---

## 🚀 Getting Started

### Prerequisites
- **Node.js**: v18 or newer
- **Python**: 3.10+
- **Ollama**: [Download from ollama.com](https://ollama.com) (optional for full generative synthesis)

---

### 1. Backend Setup

```bash
# Navigate to project root
cd backend

# Install Python dependencies
py -m pip install -r requirements.txt

# (Optional) Generate rich sample technical PDFs (OS, DBMS, Networks)
py create_sample_docs.py

# Start FastAPI server
py -m uvicorn app.main:app --reload --port 8000
```
FastAPI interactive docs will be live at: `http://localhost:8000/api/docs`

---

### 2. Frontend Setup

```bash
# In another terminal window:
cd frontend

# Install packages
npm install

# Start Vite development server
npm run dev
```
Frontend web application will be live at: `http://localhost:5173`

---

### 3. Ollama Setup (Local LLM)

```bash
# Start Ollama service
ollama serve

# Pull your preferred local model
ollama run llama3
```

---

## 📋 Demonstration Flow

1. **Register**: Sign up with name, email, and password.
2. **Dashboard**: Observe dynamic workspace counters (Documents, Questions, Chunks, AI Status).
3. **Upload Technical Notes**: Drag and drop any technical PDF (e.g. `Operating Systems.pdf` from `data/sample_docs/`).
4. **Inspect Pipeline**: Watch the 5-step processing timeline -> open Document Details -> inspect Chunks with 384-dim badges.
5. **Ask AI**:
   - Query: *"What are the four necessary conditions for deadlock?"*
   - Observe grounded response, response latency (~1.8s), and citations (*Operating Systems.pdf, Page 2, Sim 0.91*).
6. **Hallucination Test**:
   - Query: *"How to bake a chocolate chip cookie?"*
   - Observe immediate *"No relevant information found"* guardrail response.
7. **History**: Review past logged conversation threads.
8. **Evaluation Benchmark**: Click *"Run Evaluation"* on the Evaluation dashboard to compute real retrieval accuracy % and download CSV logs.

---

## 📂 Project Directory Structure

```
ai-technical-knowledge-assistant/
├── backend/
│   ├── app/
│   │   ├── api/          # REST API route handlers (auth, docs, chat, ai, eval, dash)
│   │   ├── core/         # Config, security (JWT, bcrypt), dependencies
│   │   ├── database/     # SQLAlchemy engine, models, session
│   │   ├── rag/          # Loader, chunker, embeddings, vector_store, retriever, generator
│   │   └── schemas/      # Pydantic validation models
│   ├── evaluation/       # Benchmark dataset (questions.json) & CLI runner (evaluate.py)
│   ├── requirements.txt  # Python dependencies
│   └── create_sample_docs.py
├── frontend/
│   ├── src/
│   │   ├── components/   # Sidebar, Topbar, UploadModal, CitationCard
│   │   ├── context/      # AuthContext, ThemeContext, AIStatusContext
│   │   ├── layouts/      # AppLayout, AuthLayout
│   │   ├── pages/        # Login, Register, Dashboard, Documents, AskAI, History, Eval, Settings
│   │   └── services/     # Axios client
│   ├── tailwind.config.js
│   └── package.json
├── data/                 # User documents and isolated FAISS indexes
└── README.md
```

---

## 📄 License
MIT License. Built for open-source AI education and technical interview excellence.
