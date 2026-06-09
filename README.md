# MKU Support Hub — AI-Powered Student Support System

A full-stack intelligent support platform for Mount Kenya University (MKU) students. Combines RAG (retrieval-augmented generation), multi-agent orchestration, and a modern web interface to provide fast, accurate answers to common student questions about exams, course registration, LMS access, and more.

## 🎯 Overview

**MKU Support Hub** is a three-tier application:
- **Backend**: FastAPI web server with OpenAI Agents orchestration, RAG vector search, and security guardrails.
- **Pipeline**: Python embedding and scraping pipeline to build the knowledge base.
- **Frontend**: Next.js web interface with premium dark UI (MKU color palette) and real-time chat.

The system learns from curated Q&As and web content, searches semantically similar knowledge, and routes complex issues to human support when needed.

---

## 🛠 Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Backend** | FastAPI 0.100+ | RESTful API, request routing, validation |
| **LLM Orchestration** | OpenAI Agents SDK | Multi-agent conversation, tool calling, guardrails |
| **Vector Search** | PostgreSQL + pgvector | Semantic knowledge retrieval (1536-dim embeddings) |
| **Embeddings** | OpenAI text-embedding-3-small | Convert text to semantic vectors |
| **Knowledge Pipeline** | Crawl4AI, Playwright | Web scraping and markdown extraction |
| **Frontend** | Next.js 16, React 19 | Modern UI framework, server components |
| **Styling** | Tailwind CSS 3.4, shadcn/ui | Utility-first CSS, component library |
| **Testing** | pytest, pytest-mock, httpx | Unit and integration tests |
| **Environment** | Python 3.12, Node.js 18+ | Language runtimes |

---

## 📋 Prerequisites

### System Requirements
- **Python 3.12** (for backend and pipeline)
- **Node.js 18+** (for frontend)
- **PostgreSQL 14+** with pgvector extension installed
- **Playwright browsers** (Chromium for web scraping)
- **OpenAI API key** (for embeddings and chat models)

### Required Environment Variables
Create a `.env` file in the project root:

```bash
# OpenAI
OPENAI_API_KEY=sk-...

# Database
DATABASE_HOST=localhost
DATABASE_USER=postgres
DATABASE_PASSWORD=your_password
DATABASE_NAME=mku_agent
DATABASE_PORT=5432
# OR single connection string:
# DATABASE_URL=postgresql://user:pass@host:5432/mku_agent

# FastAPI
SECRET_API_KEY=your-secure-api-key-here  # Used by web frontend to authenticate requests
ALLOWED_ORIGINS=http://localhost:3000    # CORS origins for the frontend

# Next.js (in web/.env.local)
BACKEND_API_URL=http://127.0.0.1:8000
BACKEND_API_KEY=your-secure-api-key-here  # Must match SECRET_API_KEY above
```

---

## 📁 Project Structure

```
MKU Support Hub/
├── api/                           # FastAPI backend
│   ├── main.py                    # App factory, CORS, route inclusion
│   ├── middleware/
│   │   └── auth.py                # X-API-Key header verification
│   ├── models/
│   │   └── schemas.py             # Pydantic models (ChatRequest, ChatResponse)
│   └── routers/
│       └── chat.py                # POST /chat/ endpoint (calls agents)
│
├── mku_agents/                    # Local agent definitions (avoids SDK package collision)
│   ├── team.py                    # Agent definitions (triage, vlms, academic)
│   └── tools/
│       ├── shared_tools.py        # RAG search, escalation, DB utilities
│       └── guardrails.py          # Topic and injection guardrails
│
├── pipeline/                      # Knowledge base preparation
│   ├── chunker.py                 # Markdown chunking logic
│   ├── embedder.py                # Embed curated QA and web content → database
│   ├── scraper.py                 # Legacy Crawl4AI + Playwright scraping (manual migration only)
│   └── chunker.py                 # Content segmentation
│
├── knowledge_base/                # Raw and processed knowledge
│   ├── academic/                  # Course and curriculum materials
│   ├── curated_qa/                # Hand-curated Q&A (highest priority)
│   ├── ict_support/               # IT and system support docs
│   ├── pdfs/                      # Extracted PDF content
│   ├── vlms/                      # VLMS-specific help (exams, registration, etc.)
│   └── scraped_content/           # Archived web-crawled markdown
│
├── db/
│   └── schema.sql                 # PostgreSQL + pgvector table and index
│
├── tests/                         # pytest suite
│   ├── conftest.py                # FastAPI TestClient fixture
│   ├── test_api_chat.py           # Chat endpoint tests
│   └── test_embedder.py           # Pipeline embedding tests
│
├── web/                           # Next.js frontend
│   ├── app/
│   │   ├── page.tsx               # Home page with chat interface
│   │   ├── layout.tsx             # Root layout, font imports
│   │   ├── globals.css            # Tailwind reset, MKU radial gradient
│   │   └── api/chat/route.ts      # Next.js API route (proxies to FastAPI)
│   ├── components/
│   │   ├── ui/                    # shadcn-style primitives (Button, Card, Input, Textarea)
│   │   └── chat/
│   │       └── chat-shell.tsx     # Main chat interface component
│   ├── lib/
│   │   └── utils.ts               # Utility functions
│   ├── tailwind.config.ts         # MKU color tokens and theme extension
│   ├── next.config.ts             # Next.js build settings
│   ├── tsconfig.json              # TypeScript configuration
│   ├── package.json               # Dependencies: next, react, tailwind, lucide-react
│   └── README.md                  # Frontend setup guide
│
├── cli_chat.py                    # Local CLI for testing agents
├── requirements.txt               # Python dependencies
└── README.md                      # This file
```

---

## 🚀 Installation & Setup

### 1. Backend Setup

#### Clone the repo and enter the project directory
```bash
cd /path/to/MKU\ Support\ Hub
```

#### Create and activate Python virtual environment
```bash
python3.12 -m venv env
source env/bin/activate  # On Windows: env\Scripts\activate
```

#### Install Python dependencies
```bash
pip install -r requirements.txt
```

#### Set up the database
```bash
# Ensure PostgreSQL is running and pgvector extension is installed
# On Linux (Ubuntu/Debian):
sudo apt-get install -y postgresql-server-dev-16  # or your version
cd /tmp
git clone https://github.com/pgvector/pgvector.git
cd pgvector
make
sudo make install

# Then connect and enable pgvector:
psql -U postgres -d postgres
CREATE EXTENSION IF NOT EXISTS vector;
```

#### Initialize the database schema
```bash
# From the project root
psql -U postgres -d mku_agent -f db/schema.sql
```

#### Download Playwright browsers (for legacy scraper/manual migration)
```bash
python -m playwright install chromium
```

### 2. Frontend Setup

#### Navigate to frontend directory
```bash
cd web
```

#### Install Node.js dependencies
```bash
npm install
```

#### Create frontend environment file
```bash
cp .env.example .env.local
# Edit .env.local with your backend URL and API key
```

### 3. Environment Configuration

Verify your `.env` file in the project root:
```bash
OPENAI_API_KEY=sk-...
DATABASE_HOST=localhost
DATABASE_USER=postgres
DATABASE_PASSWORD=...
DATABASE_NAME=mku_agent
SECRET_API_KEY=your-api-key
ALLOWED_ORIGINS=http://localhost:3000
```

---

## 📚 Usage

### Option 1: CLI Testing (Local Agent Testing)

For quick agent testing without the web server:

```bash
# Activate venv
source env/bin/activate

# Run interactive CLI
python cli_chat.py
```

Example interaction:
```
====================================================
  MKU VLMS AI Support - Local Terminal Testing
  Powered by OpenAI Agents SDK
  Type 'exit' to quit.
====================================================

Student: How do I register for exams?
[Agent processes, searches knowledge base, returns answer]
```

### Option 2: FastAPI Web Server

```bash
# Ensure venv is activated
source env/bin/activate

# Start FastAPI server (runs on http://127.0.0.1:8000)
uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
```

Check the health endpoint:
```bash
curl http://127.0.0.1:8000/health
```

### Option 3: Full Stack (Backend + Frontend)

In **Terminal 1** (Backend):
```bash
source env/bin/activate
uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
```

In **Terminal 2** (Frontend):
```bash
cd web
npm run dev
```

Open http://localhost:3000 in your browser. Chat interface loads, posts to `/api/chat` → FastAPI `/chat/` → Agent orchestration.

---

## 🛠️ Recent Admin & Operational Features (Implemented)

These features were added to improve intake, admin workflows, and operational robustness.

- Admin upload API: `POST /admin/uploads/file` — upload knowledge-base PDFs as an admin and optionally auto-ingest. The endpoint validates PDFs, stores the file in `knowledge_base/pdfs`, creates a `knowledge_uploads` record, extracts text and chunks, and then refreshes the active global KB from completed admin uploads.
- Frontend admin console: the Next.js admin dashboard (`web/components/admin/admin-dashboard.tsx`) now includes a promoted upload area, verification tools, approve/reject/rollback actions, per-row details, and inline ingestion/job status badges. The UI talks to FastAPI via server-side proxy routes under `web/app/api/admin/`.
- Durable KB refresh jobs: refresh work is tracked with an `ingestion_jobs` table (migration `006_create_ingestion_jobs.sql`). Auto-ingest starts a background job that rebuilds the global KB from completed admin uploads; the API exposes `GET /admin/ingest/{job_id}` for status queries.
- Admin users & RBAC: `admin_users` migration (005) creates a simple admin user table mapping API keys to `admin_user_id`. A helper CLI `scripts/create_admin_user.py` is included to seed admin keys. `api/middleware/auth.py` prefers DB-backed admin lookup and falls back to `SECRET_API_KEY` for development.
- Embedding fallback + alerts: embedding calls use a primary/fallback model strategy and record operational alerts in `alert_events` when fallbacks or errors occur. Helper functions ensure tables exist at runtime to avoid admin UI 500s when migrations are missing.
- Connection-pool robustness: the DB connection pool now calls `conn.rollback()` on release to avoid reusing aborted transactions (fixes InFailedSqlTransaction errors seen in tests and runtime).

These changes have unit tests and were validated locally (backend pytest suite passes; Next.js builds successfully). See `db/migrations/` for the new SQL migration files.

### How to seed an admin key (quick)

Run:

```bash
source env/bin/activate
python3 scripts/create_admin_user.py --id admin --name "Admin User"
# note: the script prints an API key — set this as BACKEND_API_KEY in web/.env.local and SECRET_API_KEY in the backend .env
```

After seeding, sign requests from the frontend via `X-API-Key` (Next.js proxy uses `BACKEND_API_KEY`) so admin endpoints accept actions.

### Next recommended operational steps

- Apply DB migrations in production (especially migrations 004, 005, 006) before using the admin UI to avoid missing-table errors.
- Replace the temporary background thread with a resilient worker (DB-poller or Redis-backed worker) for production ingestion reliability and retries.
- Add end-to-end tests for upload → ingest → approve/reject → rollback to prevent regressions.


---

## 🏗 Architecture

### Request Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                     Browser (Next.js Frontend)                  │
│  User types message → ChatShell component                       │
└──────────────────────┬──────────────────────────────────────────┘
                       │ POST /api/chat
                       ▼
┌──────────────────────────────────────────────────────────────────┐
│              Next.js API Route (web/app/api/chat/route.ts)      │
│  Validates payload, adds SECRET_API_KEY header                  │
│  Proxies request to FastAPI backend                             │
└──────────────────────┬──────────────────────────────────────────┘
                       │ POST /chat/
                       ▼
┌──────────────────────────────────────────────────────────────────┐
│                  FastAPI Router (api/routers/chat.py)           │
│  ✓ Verify X-API-Key via auth middleware                         │
│  ✓ Validate ChatRequest (session_id, message, student_id)       │
└──────────────────────┬──────────────────────────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────────────────────────┐
│              OpenAI Agents SDK (mku_agents/team.py)             │
│  1. Load triage_agent (decides routing)                         │
│  2. Execute Runner.run_sync(agent, message)                     │
│  3. Agent may call tools:                                       │
│     - rag_search_tool: Query mku_knowledge via pgvector        │
│     - escalate_tool: Flag for human handoff                     │
│  4. Guardrails checked (injection, topic)                       │
└──────────────────────┬──────────────────────────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────────────────────────┐
│              PostgreSQL + pgvector (Knowledge Store)            │
│  Stores embeddings, returns top-K semantically similar chunks   │
└──────────────────────────────────────────────────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────────────────────────┐
│         Final ChatResponse (to FastAPI, then Frontend)          │
│  {                                                               │
│    "session_id": "...",                                          │
│    "response": "Answer text",                                    │
│    "escalated": false                                            │
│  }                                                               │
└──────────────────────────────────────────────────────────────────┘
```

### Knowledge Base Pipeline

```
Admin-approved PDFs
  ↓
[Upload] → [Chunker] → [Embedder]
  ↓            ↓          ↓
knowledge_base/pdfs   Text chunks  OpenAI API
         (1536-dim vectors)
  ↓
Global mku_knowledge table (rebuilt from completed admin uploads)
  ↓
HNSW index for fast ANN search
  ↓
Available to agents via rag_search_tool
```

---

## 🧪 Testing

### Run All Tests

```bash
source env/bin/activate
pytest -v
```

### Run Specific Test Suite

```bash
# API tests
pytest tests/test_api_chat.py -v

# Embedder tests
pytest tests/test_embedder.py -v
```

### Test Coverage

#### `test_api_chat.py`
- `test_web_chat_success`: Chat endpoint returns valid response
- `test_web_chat_escalated_flag`: Escalation marker detected correctly
- `test_web_chat_guardrail_blocks`: Guardrail violations return 400

#### `test_embedder.py`
- `test_embed_curated_qa_inserts`: Embedder inserts curated Q&A into database

---

## 🔌 API Specification

### POST /chat/

**Description**: Submit a message to the support agent and receive a response.

**Authentication**: Required (`X-API-Key` header)

**Request Body** (JSON):
```json
{
  "session_id": "uuid-or-string",
  "message": "How do I register for exams?",
  "student_id": "optional-student-id"
}
```

**Response** (200 OK):
```json
{
  "session_id": "uuid-or-string",
  "response": "To register for exams, visit the exam portal...",
  "escalated": false
}
```

---

## 📄 PDF Upload & Analysis (new)

This project supports server-side PDF upload, text extraction, chunked embedding (vector RAG), and agent-driven analysis or generation. Files are stored under `knowledge_base/pdfs` and indexed so agents can cite exact PDF passages.

Key backend endpoints:
- `POST /api/pdf/upload?session_id=...&student_id=...` — multipart form `file` (PDF). Returns `filename` (safe server name), `extracted_text_snippet`, and `chunk_count`.
- `POST /api/pdf/analyze` — params: `session_id`, `filename`, `action` (`summary` | `question` | `generate`), optional `question`, optional `output_format` (`markdown`|`pdf`|`doc`). Returns analysis text and, if `action=generate` and `output_format` is `pdf`/`doc`, a base64 file payload.

Important environment variables (optional defaults provided):
- `MAX_PDF_SIZE_MB` (default 20) — maximum allowed upload size.
- `MAX_PDFS_PER_DAY` (default 5) — per-session daily PDF upload limit enforced by analytics.

Behavior notes:
- Upload will extract text and persist chunk embeddings (OpenAI `text-embedding-3-small`) for later retrieval.
- The analysis flow performs a semantic search over stored PDF chunks and builds prompts for the `PDF Learning Generator` agent that cite evidence in the form `[PDF p.{page} c.{chunk}]`.
- Files are **not** generated automatically — generation (PDF/DOC) happens only when the user requests `action=generate` or the UI triggers an explicit export.

Frontend notes:
- The chat UI (`web/components/chat/chat-shell.tsx`) includes a PDF upload button. After upload you can choose `Summarize`, `Ask question`, or `Generate learning file`.
- When generating files, you can select the output format; the backend returns a base64 payload which the UI downloads automatically.

Security & limits:
- API requests require the `X-API-Key`/`SECRET_API_KEY` authentication used elsewhere in the project.
- Uploads are rate-limited; analytics are recorded in `chat_usage` to enforce daily limits.

If you'd like, I can also add a small example script that uploads a PDF and requests a summary (curl + jq) to the `examples/` folder.

---

## 📄 PDF Upload & Analysis (New)

This project now supports uploading PDFs, extracting their text server-side, and running an agent-driven analysis flow that can (a) summarize the full document, (b) answer questions about the document, or (c) generate a student-friendly learning file (markdown → PDF/DOC/DOCX placeholder).

Key endpoints and behaviors:

- `POST /api/pdf/upload?session_id=...` — Upload a PDF file. The server will:
  - enforce `MAX_PDF_SIZE_MB` and per-session `MAX_PDFS_PER_DAY` limits (env-configurable),
  - save the uploaded file to `knowledge_base/pdfs/` as `{sessionId}_{timestamp}_{originalName}`,
  - extract a short text snippet and return it in the response,
  - chunk the PDF, compute embeddings, and store chunks in `pdf_chunks` for later RAG retrieval.

- `POST /api/pdf/analyze` — Analyze a previously uploaded PDF. Parameters: `session_id`, `filename` (the stored safe name returned by `/upload`), `action` in `summary|question|generate`, optional `question` for `action=question`, and optional `output_format` (`markdown|pdf|doc`). Behavior:
  - Runs a `pdf_agent` which retrieves the most relevant PDF chunks via vector similarity and answers/creates output based on those cited passages.
  - When `action=generate` and `output_format` is `pdf` or `doc`, the server converts the generated markdown into a downloadable file and returns a base64 payload.

Design notes & guarantees:
- Files are processed server-side to avoid sending user documents to external services from the browser.
- The agent uses chunk-level RAG to cite the exact PDF pages/chunks used in its reasoning (citations like `[PDF p.3 c.2]`).
- File generation is performed only when explicitly requested by the user (`action=generate`); simple summaries or Q&A do not auto-generate files.
- The system records lightweight usage events to support daily quotas and analytics; analytics failures do not block user flows.

Environment variables added/used for PDF flows (also settable in `.env`):

- `MAX_PDFS_PER_DAY` — daily per-session PDF uploads (default: 5).
- `MAX_PDF_SIZE_MB` — maximum allowed PDF upload size (default: 20).

Frontend notes:
- The chat UI (`web/components/chat/chat-shell.tsx`) includes a PDF upload control and three actions: Summarize, Ask question, and Generate learning file. When generating a file you can select the output format (Markdown/PDF/DOC).
- Generated files are returned inline as base64 and the frontend auto-downloads them.

If you want, I can also add a short `curl` snippet demonstrating an upload + analyze + download flow and add an end-to-end smoke test under `tests/`.

**Response** (400 Bad Request):
```json
{
  "detail": "Message blocked by security guardrails."
}
```

**Response** (401 Unauthorized):
```json
{
  "detail": "API key missing. Next.js backend must provide X-API-Key header."
}
```

**Response** (403 Forbidden):
```json
{
  "detail": "Invalid API key"
}
```

### GET /health

**Description**: Health check endpoint.

**Response** (200 OK):
```json
{
  "status": "ok",
  "service": "mku-web-agent",
  "database": "connected"
}
```

---

## 🎨 Frontend

### MKU Design System

The frontend uses a premium dark theme aligned with MKU branding:

**Color Palette** (from `web/tailwind.config.ts`):
```typescript
colors: {
  mku: {
    bg: '#0a0a0f',           // Deep near-black
    cyan: '#42d6ff',         // Accent blue
    purple: '#9b7bff',       // Accent purple
    emerald: '#2ee6a6',      // Success green
    amber: '#ffbf69',        // Warning orange
    rose: '#ff7aa8',         // Error pink
    muted: '#a6adbb',        // Gray text
  }
}
```

**Visual Features**:
- Radial gradient background (cyan + purple glow)
- Glass panels with `border-white/10` and `bg-white/5`
- Large border radius (`rounded-3xl`, `rounded-4xl`)
- Soft shadows and glow effects
- High-contrast white on dark

**Components** (shadcn-style):
- `Button`: Gradient or ghost variants
- `Card`: Glass panel with header, content, footer
- `Input`: Rounded text input
- `Textarea`: Multi-line message composer

### Pages

- **/** (Chat): Main chat interface with session management, quick prompts, and design notes.

---

## 🧠 Agents & Tools

### Agent Types

1. **Triage Agent**: Routes inquiries to VLMS, Academic, or Support escalation.
2. **VLMS Agent**: Handles exam registration, card generation, course access.
3. **Academic Agent**: Responds to curriculum and course-related queries.

### Tools

- **`rag_search_tool`**: Queries `mku_knowledge` table for semantically similar content.
- **`escalate_tool`**: Flags message for human escalation (sets `escalated: true`).

### Guardrails

- **`injection_guardrail`**: Detects prompt injection patterns.
- **`topic_guardrail`**: Limits responses to MKU support scope.

---

## 🔄 Development Workflow

### Adding a New Feature

1. **Backend Change**:
   - Edit files in `api/` or `mku_agents/`.
   - Add tests in `tests/`.
   - Restart FastAPI: `uvicorn api.main:app --reload`.

2. **Frontend Change**:
   - Edit files in `web/`.
   - Next.js hot-reload applies automatically.
   - Build for production: `cd web && npm run build`.

3. **Knowledge Base Update**:
  - Upload PDFs through the admin console.
  - Approve the upload to rebuild the active global KB from completed admin uploads.
  - The legacy markdown/scrape pipeline is disabled by default and should not be used as the production KB source.

4. **Legacy pipeline (manual only)**:
  - The markdown/scraping embedder is still present for archival/manual migration.
  - Only run it with `--legacy-scrape` if you intentionally want to rebuild from old site content.

### Debugging

#### Backend Errors
- Check FastAPI logs: Look for 500-level errors in the terminal.
- Database errors: Verify pgvector is installed and `mku_knowledge` table exists.
- OpenAI errors: Ensure `OPENAI_API_KEY` is set.

#### Frontend Errors
- Browser console: Press F12, check Network and Console tabs.
- Check that backend is running on `http://127.0.0.1:8000`.
- Verify `BACKEND_API_KEY` in `web/.env.local` matches backend's `SECRET_API_KEY`.

#### Test Failures
```bash
pytest -v --tb=short  # Verbose with short traceback
pytest --pdb          # Drop into debugger on failure
```

---

## 🚢 Deployment

### Backend (FastAPI)

Use a traditional Linux server with Gunicorn:
```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:8000 api.main:app
```

### Frontend (Next.js)

Deploy to Vercel for the frontend:
```bash
npm install -g vercel
vercel
```

### Database

**Backup**:
```bash
pg_dump -U postgres mku_agent > mku_agent_backup.sql
```

**Restore**:
```bash
psql -U postgres -d mku_agent < mku_agent_backup.sql
```

---

## 🤝 Contributing

### Code Style
- **Python**: Follow PEP 8. Use `black` for formatting.
- **TypeScript/React**: ESLint + Prettier (configured in `web/`).
- **SQL**: Use uppercase for keywords, lowercase for identifiers.

### Pull Request Checklist
- [ ] Tests pass: `pytest -v`
- [ ] Frontend builds: `cd web && npm run build`
- [ ] No console warnings or errors
- [ ] Docstrings added for new functions
- [ ] Commit messages are clear and descriptive

### Reporting Issues
1. Describe the problem and expected behavior.
2. Include error messages and stack traces.
3. Provide steps to reproduce.
4. Note your environment (Python version, Node version, OS).

---

## 🛠 Troubleshooting

### "Cannot import name 'Runner' from agents"
**Cause**: Local `agents/` package shadows the installed `openai-agents` package.
**Solution**: Ensure imports use `from agents import Runner` (installed SDK) and local code is in `mku_agents/`.

### "pgvector extension not found"
**Cause**: pgvector not installed on PostgreSQL server.
**Solution**: Install pgvector system extension (see Backend Setup section).

### "OPENAI_API_KEY not found"
**Cause**: Environment variable not loaded.
**Solution**: Ensure `load_dotenv()` is called in the script before any OpenAI client creation.

### "Failed to establish database connection"
**Cause**: PostgreSQL not running or credentials mismatch.
**Solution**:
```bash
# Check if PostgreSQL is running
psql -U postgres -c "SELECT version();"

# Verify credentials in .env match your Postgres user
```

### "Browser not found" (Playwright error)
**Cause**: Chromium not installed.
**Solution**: `python -m playwright install chromium`

### "Next.js build fails with module not found"
**Cause**: Dependencies not installed in `web/`.
**Solution**: `cd web && npm install && npm run build`

---

## 📞 Support

For questions or issues:
1. Check this README and inline code comments.
2. Run tests to validate your setup: `pytest -v`.
3. Enable verbose logging: `DEBUG=true npm run dev` (frontend).
4. Check backend FastAPI logs for detailed error traces.

---

## 📄 License

This project is internal to Mount Kenya University. All rights reserved.

---

## 🎓 Key Learnings & Architecture Decisions

### Why Agents SDK?
The OpenAI Agents SDK provides built-in tool calling, guardrail enforcement, and multi-turn conversation management. This keeps agent logic declarative and testable.

### Why pgvector?
Semantic search via vector embeddings (HNSW index) provides fast, accurate retrieval of relevant knowledge without keyword matching fragility.

### Why Next.js API Routes?
API routes in Next.js allow the frontend to securely proxy backend requests without exposing the backend API key to the browser. The backend validates each request via `X-API-Key` header.

### Why MKU-specific Design?
A cohesive visual identity (dark theme + cyan/purple accent) builds trust and brand recognition for university support services.

---

**Version**: 1.0.0  
**Last Updated**: May 2026  
**Maintainer**: AI Support Team
