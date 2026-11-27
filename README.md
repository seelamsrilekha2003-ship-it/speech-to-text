# AI Real-Time Speech-to-Text Transcription System

A production-quality, multilingual, real-time speech-to-text web application powered by **Google Gemini Live API**, built with **FastAPI**, **SQLAlchemy**, **MySQL**, and a custom HTML5/CSS3 frontend.

---

## Features

| Feature | Detail |
|---|---|
| **Real-time transcription** | Genuine streaming via WebSocket + AudioWorklet PCM pipeline |
| **Multilingual** | English, Hindi, Telugu, Hinglish, Tenglish — auto-detected |
| **Live interim results** | Partial transcription displayed while you speak |
| **Final results** | Locked transcription per speech segment |
| **Full CRUD** | Create, Read, Update, Delete transcriptions via REST API |
| **Pagination & Search** | Server-side, with debounced search |
| **Professional UI** | Dark SaaS dashboard, sidebar navigation, toast notifications |
| **Swagger UI** | Interactive API docs at `/docs` |
| **Health check** | `/api/health` endpoint |
| **Tests** | pytest suite with SQLite in-memory DB |

---

## Architecture

```
Browser (AudioWorklet → PCM)
    ↕ WebSocket binary frames
FastAPI Backend (/ws/transcribe)
    ↕ google-genai Gemini Live API (WSS)
         interim_input_transcription → browser JSON event
         input_transcription (final) → browser + MySQL save

REST API  ←→  SQLAlchemy ORM  ←→  MySQL
```

---

## Project Structure

```
speech-to-text/
├── app/
│   ├── main.py                   # FastAPI app, CORS, static files, lifespan
│   ├── database.py               # SQLAlchemy engine + session + init_db()
│   ├── config.py                 # Pydantic settings from .env
│   ├── models/transcription.py   # SQLAlchemy model
│   ├── schemas/transcription.py  # Pydantic request/response schemas
│   ├── routers/transcription.py  # REST CRUD endpoints
│   ├── services/gemini_service.py# Gemini Live API session manager
│   ├── crud/transcription.py     # DB CRUD helpers
│   └── websocket/speech_handler.py # WS bridge: browser ↔ Gemini
├── frontend/
│   ├── index.html                # Live transcription recorder page
│   ├── dashboard.html            # Transcription history dashboard
│   ├── css/style.css             # Dark SaaS design system
│   └── js/
│       ├── app.js                # Mic capture, AudioWorklet, WS streaming
│       ├── pcm-processor.js      # AudioWorklet PCM processor (worker thread)
│       └── transcription.js      # Dashboard CRUD + pagination
├── tests/
│   ├── conftest.py               # SQLite test fixtures
│   ├── test_transcriptions.py    # 15 CRUD endpoint tests
│   └── test_websocket.py         # WebSocket protocol tests
├── .env.example                  # Environment template
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Prerequisites

- **Python 3.11+**
- **MySQL 8.0+** (MariaDB 10.6+ also works)
- **Google Gemini API Key** (free tier at [aistudio.google.com](https://aistudio.google.com))
- A modern browser (Chrome/Edge/Firefox) with microphone access

---

## Quick Start

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/speech-to-text.git
cd speech-to-text
```

### 2. Create and activate virtual environment

```bash
# Windows
python -m venv .venv
.\.venv\Scripts\activate

# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment

```bash
cp .env.example .env
```

Edit `.env`:

```env
GEMINI_API_KEY=your_gemini_api_key_here
DATABASE_URL=mysql+pymysql://root:yourpassword@localhost:3306/speech_to_text_db
```

> **Never commit `.env` to version control.**

### 5. Set up MySQL

Option A — Let the app create everything automatically:
```
# Just make sure MySQL is running and your user has CREATE DATABASE privilege.
# The app creates speech_to_text_db and the transcriptions table on startup.
```

Option B — Manual setup:
```sql
CREATE DATABASE speech_to_text_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE speech_to_text_db;

CREATE TABLE transcriptions (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    transcript TEXT NOT NULL,
    language VARCHAR(100),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

### 6. Run the application

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Open **http://localhost:8000** in your browser.

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET`  | `/api/health` | Health check |
| `POST` | `/api/transcriptions` | Save a transcription |
| `GET`  | `/api/transcriptions` | List all (search, page, limit) |
| `GET`  | `/api/transcriptions/{id}` | Get one by ID |
| `PUT`  | `/api/transcriptions/{id}` | Update transcript/language |
| `DELETE` | `/api/transcriptions/{id}` | Delete |
| `WS`   | `/ws/transcribe` | Real-time audio streaming |

Swagger UI: **http://localhost:8000/docs**
ReDoc: **http://localhost:8000/redoc**

---

## WebSocket Protocol

| Direction | Type | Payload |
|-----------|------|---------|
| Browser → Server | JSON `{"type":"start"}` | Open Gemini session |
| Browser → Server | Binary | Raw 16-bit PCM audio (16kHz, mono) |
| Browser → Server | JSON `{"type":"stop"}` | Stop + auto-save |
| Browser → Server | JSON `{"type":"save","transcript":"...","language":"..."}` | Manual save |
| Browser → Server | JSON `{"type":"ping"}` | Heartbeat |
| Server → Browser | JSON `{"type":"started"}` | Session opened |
| Server → Browser | JSON `{"type":"interim","text":"..."}` | Live partial text |
| Server → Browser | JSON `{"type":"final","text":"...","language":"..."}` | Final segment |
| Server → Browser | JSON `{"type":"stopped","saved_id":123,...}` | Recording stopped |
| Server → Browser | JSON `{"type":"saved","id":123}` | Explicit save confirmed |
| Server → Browser | JSON `{"type":"error","message":"..."}` | Error |

---

## Running Tests

```bash
# No MySQL needed — tests use SQLite in-memory DB
pytest tests/ -v --tb=short
```

Expected output:
```
tests/test_transcriptions.py::test_health_check PASSED
tests/test_transcriptions.py::test_create_transcription PASSED
tests/test_transcriptions.py::test_get_transcriptions_with_data PASSED
... (all tests pass)
```

---

## Gemini Live API Notes

- **Model used**: `gemini-2.0-flash-live-001`
- **Audio format**: 16-bit PCM, 16kHz, mono (required by Gemini Live)
- **Input transcription**: Both `interim_input_transcription` (live partial) and `input_transcription` (final) are captured
- **Language detection**: Automatic; heuristic post-processing classifies Hindi/Telugu/mixed scripts
- **Free tier**: Gemini 2.0 Flash Live is available on the free tier with rate limits

> **Known limitation**: Concurrent Gemini Live sessions are limited on the free tier. For production traffic, use a paid plan and implement session pooling.

---

## Production Deployment

### Free demo deploy (Render + Neon)

1. Create a free PostgreSQL database on Neon and copy its pooled connection
   string. Keep the `sslmode=require` option.
2. In Render, create a Blueprint from this GitHub repository and select the
   Free plan. Render reads `render.yaml` to configure the web service.
3. In the Render service's environment, set:
   - `GEMINI_API_KEY` to your Gemini API key.
   - `DATABASE_URL` to the Neon connection string.
4. Open the Render URL. Live transcription uses secure WebSockets automatically.

Render's free web service sleeps after 15 minutes without traffic and can take
about a minute to wake. Neon Free is persistent but has usage limits; review the
current provider limits before sharing the app for extended use.

### Docker (recommended)

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

```bash
docker build -t speech-to-text .
docker run -p 8000:8000 --env-file .env speech-to-text
```

### Cloud Platforms

| Platform | Notes |
|----------|-------|
| **Google Cloud Run** | Native support, easy HTTPS |
| **Neon** | Managed PostgreSQL database |
| **Render** | Free tier available |
| **AWS ECS** | Use RDS for MySQL |

### HTTPS requirement

> Browsers require HTTPS for microphone access on non-localhost origins.
> Use a reverse proxy (nginx, Caddy) or a cloud platform's built-in SSL.

### nginx reverse proxy snippet

```nginx
server {
    listen 443 ssl;
    server_name yourdomain.com;
    # ... SSL config ...

    location / {
        proxy_pass http://localhost:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

---

## Publishing to GitHub

```bash
cd speech-to-text
git init
git add .
git commit -m "Initial commit: AI Speech-to-Text Transcription System"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/speech-to-text.git
git push -u origin main
```

> ⚠️ **Never push `.env`** — it is in `.gitignore`. Push `.env.example` only.

---

## Environment Variables Reference

| Variable | Required | Example |
|----------|----------|---------|
| `GEMINI_API_KEY` | ✅ Yes | `AIza...` |
| `DATABASE_URL` | ✅ Yes | `mysql+pymysql://root:pw@localhost:3306/speech_to_text_db` |
| `APP_NAME` | No | `AI Speech-to-Text Transcription` |
| `APP_VERSION` | No | `1.0.0` |
| `LOG_LEVEL` | No | `INFO` |
| `CORS_ORIGINS` | No | `http://localhost:8000` |

---

## License

MIT License — see LICENSE file.
