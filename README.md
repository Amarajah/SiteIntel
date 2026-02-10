# SiteIntel

SiteIntel is an AI-powered web crawling toolkit that analyzes website content at scale. It crawls a sample of pages from a given domain and generates a comprehensive site snapshot including page inventory, content classification, readability analysis, and AI-driven content opportunities to help teams quickly understand existing domain content and identify areas for improvement.


### Prerequisites

- Docker Desktop installed
- Python 3.13
- Node.js 22

### Setup

- Update the .env with your credentials

### Run

```bash
# Builds and starts all services
./compose.sh up --build

```

## Services

| Service | Internal Port | External Port | Description |
|---------|---------------|---------------|-------------|
| **postgres** | 5432 | 5432 | PostgreSQL 15 database |
| **redis** | 6379 | 6379 | Redis cache & message broker |
| **django** | 8000 | 3002 | Django REST API (Uvicorn ASGI server) |
| **fastapi** | 8001 | 3003 | FastAPI AI analysis service |
| **celery** | - | - | Celery worker for background tasks |
| **frontend** | 3000 | 3004 | Next.js UI with TailwindCSS |


### Local Setup (Optional - for IDE support)

**Django:**
```bash
cd backend/django
python3.13 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

**FastAPI:**
```bash
cd backend/fastapi
python3.13 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

**Frontend:**
```bash
cd frontend
pnpm install
```

## Architecture

### Data Flow
```
User → Next.js Frontend
         ↓
    Django REST API ← → PostgreSQL
         ↓              (stores crawl data)
    Celery Task
         ↓
    Scrapy Spider → Trafilatura → spaCy
         ↓                         (content extraction & NLP)
    Save to Database
         ↓
    FastAPI AI Service ← → OpenAI
         ↓                  (content classification/pages info)
    Update Database
         ↓
    WebSocket → Frontend
                (real-time updates)
```

### Key Design Decisions

- **Hybrid Backend**: Django for CRUD/auth/admin, FastAPI for AI/async operations
- **Shared Database**: Both backends access same PostgreSQL instance
- **Background Processing**: Celery handles long-running crawls
- **Real-time Updates**: WebSockets provide live progress feedback
- **Content Pipeline**: Scrapy/Playwright → Trafilatura → spaCy → OpenAI

---