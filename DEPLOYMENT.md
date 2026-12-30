# Production Deployment Guide

This guide walks through deploying **AI Technical Knowledge Assistant** live with:
- **Database**: Managed **PostgreSQL** (Render Postgres, Neon, or Supabase) — persistent users, sessions, password resets, audit logs, documents, chats, and settings.
- **Backend API**: **FastAPI + Docker** on **Render** (uses CPU-only PyTorch so builds stay lean and reliable).
- **Frontend SPA**: **React + Vite** on **Vercel**.
- **Cloud LLM**: **Google Gemini API** (server-side only; never exposed to the browser).

---

## 1. Push Latest Changes to GitHub

From your project root:

```bash
git status
git add .
git commit -m "feat: production auth with DB sessions, PostgreSQL support, and cloud deployment config"
git push origin main
```

> Make sure `backend/.env`, `frontend/.env`, `backend/data/app.db`, and `backend/data/users/` are NOT committed (they are already ignored in `.gitignore`).

---

## 2. Deploy Backend + PostgreSQL Database (Render)

### Option A — 1-Click Blueprint (`render.yaml`) *(Recommended)*
1. Sign in to [Render](https://render.com/).
2. Click **New +** → **Blueprint**.
3. Connect your GitHub repository (`Abhiram12344/AI-Technical-Knowledge`).
4. Render automatically detects [`render.yaml`](./render.yaml) and provisions:
   - PostgreSQL database: `ai-technical-knowledge-db`
   - FastAPI Docker service: `ai-technical-knowledge-backend`
   - Auto-generated strong `SECRET_KEY` and wired `DATABASE_URL`
5. When prompted, fill in:
   - `GEMINI_API_KEY`: your API key from [Google AI Studio](https://aistudio.google.com/)
   - `FRONTEND_URL`: temporarily `https://placeholder.vercel.app` (update right after Step 3)
   - *(Optional for real password-reset emails)*: `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`
6. Click **Apply** and wait for the deploy to turn **Live**.
7. Copy your backend URL, e.g.:
   `https://ai-technical-knowledge-backend.onrender.com`
8. Verify database connectivity: open `https://<your-backend-url>/health` in your browser. Confirm:
   ```json
   {
     "status": "healthy",
     "environment": "production",
     "database": { "connected": true, "dialect": "postgresql", "error": null }
   }
   ```

> **Note on free-tier PostgreSQL & RAM**:
> - If you prefer a free **non-expiring** Postgres DB instead of Render's expiring free Postgres, create a free database on [Neon](https://neon.tech/) or [Supabase](https://supabase.com/), copy its `postgresql://...?sslmode=require` connection string, and set it as `DATABASE_URL` on Render.
> - Because `sentence-transformers` + `torch` require ~600–900 MB RAM when loaded, Render's **Starter** plan (`plan: starter`) is recommended in `render.yaml` to avoid OOM restarts.

---

## 3. Deploy Frontend (Vercel)

1. Sign in to [Vercel](https://vercel.com/).
2. Click **Add New…** → **Project** and import `Abhiram12344/AI-Technical-Knowledge`.
3. Configure:
   - **Framework Preset**: `Vite`
   - **Root Directory**: `frontend`
   - **Build Command**: `npm run build`
   - **Output Directory**: `dist`
4. Add Environment Variable:
   - `VITE_API_URL` = `https://<your-backend-url>.onrender.com/api`
5. Click **Deploy**.
6. Copy your live Vercel URL, e.g. `https://ai-technical-knowledge.vercel.app`.

---

## 4. Wire CORS & Finalize Production Security

1. Go back to **Render** → `ai-technical-knowledge-backend` → **Environment**.
2. Set `FRONTEND_URL` to your exact live Vercel URL (no trailing slash), e.g.:
   `https://ai-technical-knowledge.vercel.app`
3. If you attach a custom domain, add it to `ALLOWED_ORIGINS` (comma-separated).
4. Save changes so Render restarts with the updated CORS origin.

---

## 5. Production Verification Checklist

- [ ] `GET https://<backend>/health` returns `"status": "healthy"` and `"dialect": "postgresql"`.
- [ ] Register a real account on `https://<frontend>/register` (password strength meter passes all 5 rules).
- [ ] Sign out and sign back in on `https://<frontend>/login` with **Keep me signed in** checked.
- [ ] Refresh the browser tab — user remains signed in via DB-backed session validation (`/api/auth/me` + automatic token rotation on `/api/auth/refresh`).
- [ ] Open **Settings → Account & Security** — verify display name edit, active session list, and audit log events are persisted in PostgreSQL.
- [ ] Verify wrong passwords lock the account after 5 failed attempts (HTTP `429`).
- [ ] Confirm **Forgot Password** sends real email when SMTP is configured (and never leaks tokens when `ENVIRONMENT=production`).
- [ ] Upload a PDF and ask a question using **Google Gemini**; verify grounded citations return properly.

---

## 6. Local Development Quickstart

```bash
# Backend
cd backend
cp .env.example .env
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# Frontend (new terminal)
cd frontend
cp .env.example .env
npm install
npm run dev
```
In local development (`ENVIRONMENT=development`):
- Database defaults to SQLite (`backend/data/app.db`).
- If SMTP is not configured, **Forgot Password** displays a labeled development preview link so you can test the full database reset token flow locally.
