# AI Technical Knowledge Assistant 🧠

An enterprise-grade, full-stack **RAG-based technical document knowledge assistant** supporting **dual LLM providers**: **Local Ollama** (for zero-cost private local development) and **Google Gemini** (for globally deployed cloud production).

Upload technical notes, research papers, specifications, and books (e.g. Operating Systems, DBMS, Computer Networks, Machine Learning), extract page-by-page semantics with PyMuPDF, search with user-isolated FAISS vector stores, and generate grounded answers with precise page citations.

---

## 🌟 Dual-Provider Architecture Overview

```
                                    ┌── OllamaProvider  ──> Local LLM (llama3.2, mistral, etc.) [Local Dev]
React (Vite / Vercel) ──> FastAPI ─┤
                                    └── GeminiProvider  ──> Google Gemini API (gemini-1.5-flash) [Production]
```

```mermaid
graph TD
    User([Authenticated User]) -->|HTTPS / JWT| Frontend[React + Vite Frontend\n(Vercel)]
    Frontend -->|REST APIs| FastAPI[FastAPI Backend\n(Render / Local)]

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
        Prompt --> Router{LLM Provider Router}
        Router -->|Local Development| Ollama[Local Ollama LLM Runtime]
        Router -->|Production / Cloud| Gemini[Google Gemini Cloud API]
        Ollama --> Answer[Grounded Answer + Page Source Citations]
        Gemini --> Answer
        Answer --> Frontend
    end
```

---

## ✨ Features

- **🌐 Dual LLM Provider Support (Ollama & Google Gemini)**:
  - **Local Ollama**: 100% offline, private, zero-cost local LLM inference (`llama3.2`, `llama3`, `mistral`, `qwen2`, `gemma2`, `phi3`).
  - **Google Gemini API**: High-speed, highly accurate cloud inference (`gemini-1.5-flash`, `gemini-2.0-flash`, `gemini-1.5-pro`, `gemini-2.5-flash`) for cloud deployments without requiring GPU servers.
  - **Provider Selector & Indicator**: Seamlessly switch providers on the fly in the Ask AI interface or profile settings.
  - **Automatic Fallback**: Clear notification and 1-click switch to Gemini if Ollama is offline.
- **🎨 Modern Developer Tool UI (Stitch Architecture)**:
  - Custom design tokens, typography (`Geist`, `Inter`, `JetBrains Mono`), dark/light themes, bento grid layout.
- **🔒 Secure Authentication & Strict User Isolation**:
  - JWT tokens with bcrypt password hashing.
  - Isolated FAISS vector store per user (`data/users/<user_id>/vector_store/`), guaranteeing cross-tenant privacy.
  - Server-side `GEMINI_API_KEY` protection: API keys are **never** exposed to the browser.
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

---

## 🛠️ Tech Stack

| Layer | Technologies | Purpose |
| :--- | :--- | :--- |
| **Frontend** | React 19, Vite, Tailwind CSS, Lucide React, React Router | Modern, responsive developer UI (deployable to Vercel) |
| **Backend API** | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy | High-performance asynchronous REST API (deployable to Render) |
| **Database** | SQLite | Users, documents, chunk metadata, conversations, logs |
| **PDF Processing** | PyMuPDF (`fitz`) | Fast, page-aware text and layout extraction |
| **Embeddings** | `sentence-transformers` (`all-MiniLM-L6-v2`) | Local 384-dimensional dense vectorization |
| **Vector Database** | `FAISS` (`faiss-cpu`) | User-isolated Cosine Similarity vector index |
| **Local LLM** | `Ollama` | Local offline inference (`llama3.2`, `mistral`, etc.) |
| **Cloud LLM** | `Google Gemini API` | Fast serverless cloud inference (`gemini-1.5-flash`, etc.) |

---

## ⚙️ Environment Variables

### Backend (`backend/.env`)

| Variable | Default | Description |
| :--- | :--- | :--- |
| `LLM_PROVIDER` | `ollama` | Active provider: `ollama` (local) or `gemini` (cloud/production) |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Endpoint for local Ollama service |
| `OLLAMA_MODEL` | `llama3.2` | Preferred Ollama model name |
| `OLLAMA_TIMEOUT_SECONDS` | `60` | Request timeout for Ollama |
| `GEMINI_API_KEY` | *(empty)* | Google Gemini API key (from Google AI Studio) |
| `GEMINI_MODEL` | `gemini-1.5-flash` | Preferred Gemini model (`gemini-1.5-flash`, `gemini-2.0-flash`, `gemini-1.5-pro`) |
| `GEMINI_TIMEOUT_SECONDS` | `30` | Request timeout for Gemini API calls |
| `SECRET_KEY` | *(dev key)* | Secret key for JWT signing |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `1440` | JWT token validity in minutes |
| `DATABASE_URL` | `sqlite:///./data/app.db` | SQLite or PostgreSQL connection string |
| `FRONTEND_URL` | `http://localhost:5173` | Allowed CORS frontend URL (e.g. `https://your-app.vercel.app`) |
| `ALLOWED_ORIGINS` | *(empty)* | Optional comma-separated additional CORS origins |

### Frontend (`frontend/.env`)

| Variable | Default | Description |
| :--- | :--- | :--- |
| `VITE_API_URL` | `http://localhost:8000/api` | Base API URL pointing to the FastAPI backend |

---

## 🚀 Local Development Setup

### Prerequisites
- **Node.js**: v18 or newer
- **Python**: 3.10+
- **Ollama**: [Download from ollama.com](https://ollama.com) (for local LLM)

### 1. Backend Setup

```bash
# Navigate to backend directory
cd backend

# Create and activate virtual environment (optional but recommended)
python -m venv venv
# On Windows:
.\venv\Scripts\activate
# On Linux/macOS:
# source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Copy environment variables
cp .env.example .env

# (Optional) Generate sample technical PDFs
python create_sample_docs.py

# Start FastAPI server
python -m uvicorn app.main:app --reload --port 8000
```
API interactive docs will be available at: `http://localhost:8000/api/docs`

### 2. Frontend Setup

```bash
# In a new terminal window:
cd frontend

# Copy environment file
cp .env.example .env

# Install packages
npm install

# Start Vite development server
npm run dev
```
Frontend web application will be live at: `http://localhost:5173`

### 3. Local Ollama Setup (Optional for Local LLM)

```bash
# Start Ollama service
ollama serve

# In another terminal, pull your preferred model
ollama run llama3.2
```

### 4. Google Gemini Setup (Optional for Local Cloud LLM)

1. Get a free Gemini API key from [Google AI Studio](https://aistudio.google.com/).
2. In `backend/.env`, set:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   GEMINI_MODEL=gemini-1.5-flash
   ```
3. In the web interface (Ask AI or Settings), switch the provider to **Google Gemini**.

---

## 🌐 Production Deployment Guide

### Architecture Strategy
- **Frontend**: Deployed to **Vercel** (static React/Vite SPA).
- **Backend**: Deployed to **Render** (FastAPI Python Web Service).
- **LLM**: **Google Gemini API** (`gemini-1.5-flash`) handles cloud LLM inference, eliminating the need to run heavy local GPU servers in production.

---

### Step 1: Deploy Backend to Render

1. Push your repository to GitHub.
2. Log in to [Render](https://render.com/) and click **New +** -> **Web Service**.
3. Connect your GitHub repository.
4. Configure the Web Service:
   - **Name**: `ai-technical-knowledge-backend`
   - **Root Directory**: `backend`
   - **Runtime**: `Python 3`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
5. Under **Environment Variables**, add:
   - `LLM_PROVIDER`: `gemini`
   - `GEMINI_API_KEY`: `your_actual_google_gemini_api_key`
   - `GEMINI_MODEL`: `gemini-1.5-flash`
   - `SECRET_KEY`: `generate-a-strong-random-secret-key`
   - `FRONTEND_URL`: `https://your-frontend-app.vercel.app` (or `*` temporarily)
6. Click **Create Web Service**. Note your Render URL (e.g. `https://ai-technical-knowledge-backend.onrender.com`).

---

### Step 2: Deploy Frontend to Vercel

1. Log in to [Vercel](https://vercel.com/) and click **Add New...** -> **Project**.
2. Import your GitHub repository.
3. Configure the project:
   - **Framework Preset**: `Vite`
   - **Root Directory**: `frontend`
4. Under **Environment Variables**, add:
   - `VITE_API_URL`: `https://ai-technical-knowledge-backend.onrender.com/api` (replace with your Render backend URL).
5. Click **Deploy**.
6. Once deployed, copy your Vercel URL (e.g. `https://your-app.vercel.app`) and update `FRONTEND_URL` in your Render backend settings.

---

## 🧪 Testing & Verification

Run the comprehensive automated test suite across all RAG and LLM components:

```bash
cd backend
python -m pytest tests/
```

Test coverage includes:
- `test_llm_providers.py`: Ollama & Gemini generation, missing API key handling, quota 429 rate-limiting, authentication 403 handling, timeout recovery, and API key sanitization.
- `test_api_gemini.py`: Provider status endpoint, user settings persistence, and end-to-end question answering via Gemini.
- `test_rag_pipeline.py`: Page-aware chunking, SentenceTransformers embedding vectors (384-dim), FAISS similarity search, and tenant isolation.
- `test_auth.py` & `test_api.py`: JWT authentication, protected endpoints, and dashboard stats.

---

## 📋 Demonstration Flow

1. **Register & Login**: Sign up with name, email, and password.
2. **Dashboard**: View active workspace counters, document count, and AI status.
3. **Upload Technical Notes**: Drag and drop any technical PDF (e.g. `Operating Systems.pdf`).
4. **Inspect Pipeline**: Watch the 5-step processing timeline -> inspect extracted chunks with 384-dim badges.
5. **Ask AI with Local Ollama**:
   - Select **Local Ollama**.
   - Query: *"What are the four necessary conditions for deadlock?"*
   - Observe grounded response, citations, and latency.
6. **Ask AI with Google Gemini**:
   - Switch AI engine to **Google Gemini**.
   - Query: *"Explain database ACID properties with real-world examples."*
   - Observe instant cloud response, citations, and `gemini-1.5-flash (Google Gemini)` badge.
7. **Offline Fallback Demo**:
   - If Ollama is stopped, observe the clear offline notification with a 1-click button to switch to Google Gemini.
8. **Evaluation Benchmark**:
   - Navigate to the **Evaluation** tab.
   - Click *"Run Evaluation"* to benchmark retrieval precision against standard OS/DBMS/Network questions and download CSV reports.

---

## 📂 Project Directory Structure

```
ai-technical-knowledge-assistant/
├── backend/
│   ├── app/
│   │   ├── api/          # REST API endpoints (auth, docs, chat, ai, eval, dash)
│   │   ├── core/         # Settings (Ollama & Gemini config), security, dependencies
│   │   ├── database/     # SQLAlchemy engine, SQLite migration helper, models
│   │   ├── rag/          # Loader, chunker, embeddings, vector_store, retriever, generator, llm_providers
│   │   └── schemas/      # Pydantic validation models (ChatRequest, Settings, etc.)
│   ├── evaluation/       # Benchmark dataset (questions.json)
│   ├── tests/            # Automated test suites (pytest)
│   ├── requirements.txt  # Python dependencies
│   ├── .env.example      # Backend environment variables template
│   └── create_sample_docs.py
├── frontend/
│   ├── src/
│   │   ├── components/   # Sidebar, Topbar (with provider indicator), CitationCard, UploadModal
│   │   ├── context/      # AuthContext, ThemeContext, AIStatusContext (dual provider state)
│   │   ├── layouts/      # AppLayout, AuthLayout
│   │   ├── pages/        # AskAI (with provider toggle), Settings, Dashboard, Documents, History, Eval
│   │   └── services/     # Axios client with VITE_API_URL normalization
│   ├── vercel.json       # Vercel SPA routing rewrites
│   ├── .env.example      # Frontend environment variables template
│   ├── tailwind.config.js
│   └── package.json
├── data/                 # User documents and isolated FAISS indexes
├── vercel.json           # Root SPA routing configuration
└── README.md
```

---

## 📄 License
MIT License. Built for open-source AI education and technical interview excellence.
