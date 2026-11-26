# RSA Studio – Student Interview Performance & Feedback Report Automation

RSA Studio is a stateless, cloud-ready web application for placement teams to convert student interview follow-up audio recordings into structured Recruitment Student Assessment (RSA) Word reports (`.docx`).

## Key Architecture & Privacy Guarantees

- **Stateless Design:** No database (no PostgreSQL, MongoDB, Supabase, Firebase, or MySQL).
- **Zero Permanent Storage:** Active company sessions and approved reports live exclusively in React browser tab memory.
- **Immediate Cleanup:** Temporary backend audio files are deleted immediately inside `finally` blocks after transcription, even if processing fails.
- **Direct Browser Downloads & Optional Google Docs Export:** Individual (`CompanyName_StudentName_RSA.docx`) and consolidated master (`CompanyName_RSA_Master_Report.docx`) reports download directly to the browser, and can optionally be saved directly into Google Docs via Google OAuth (`drive.file` scope).
- **Backend-Only AI Keys:** Groq (and optional OpenAI fallback) API credentials stay strictly on the FastAPI backend.

## Project Structure

```text
RSA_Project/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI routes, CORS, rate limit, cleanup
│   │   ├── config.py                # Pydantic settings from env vars
│   │   ├── schemas.py               # RSA report & API request/response models
│   │   ├── services/
│   │   │   ├── openai_service.py    # Transcription + structured JSON RSA report generation
│   │   │   └── docx_service.py      # Individual & master .docx builders
│   │   └── utils/
│   │       └── file_utils.py        # Audio format/size validation & temp cleanup
│   ├── tests/                       # Pytest unit & integration tests
│   ├── .env.example
│   ├── requirements.txt
│   ├── Procfile
│   └── render.yaml
└── frontend/
    ├── src/
    │   ├── api/client.js            # Direct XHR/fetch client to FastAPI
    │   ├── components/              # Modular SaaS UI components
    │   ├── utils/format.js          # Audio validation & UI helpers
    │   ├── App.jsx
    │   └── main.jsx
    ├── .env.example
    ├── vercel.json
    └── package.json
```

## Local Development

### 1. Backend (FastAPI)

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
# Add your GROQ_API_KEY in backend/.env
uvicorn app.main:app --reload --port 8000
```

Run backend tests:

```bash
cd backend
pytest -v
```

### 2. Frontend (React + Vite + Tailwind CSS)

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Open `http://localhost:5173`.

## Environment Variables

### Backend (`backend/.env`)

| Variable | Description | Default |
| --- | --- | --- |
| `GROQ_API_KEY` | Groq API key (primary provider for Whisper transcription & LLM report generation) | `""` |
| `GROQ_BASE_URL` | Groq OpenAI-compatible API base URL | `https://api.groq.com/openai/v1` |
| `GROQ_TRANSCRIPTION_MODEL` | Groq Whisper transcription model (`whisper-large-v3-turbo` or `whisper-large-v3`) | `whisper-large-v3-turbo` |
| `GROQ_TEXT_MODEL` | Groq LLM for structured RSA report JSON (`openai/gpt-oss-120b`, `llama-3.3-70b-versatile`, etc.) | `openai/gpt-oss-120b` |
| `OPENAI_API_KEY` | Optional OpenAI fallback key (used only if `GROQ_API_KEY` is unset) | `""` |
| `FRONTEND_ORIGINS` | Comma-separated allowed CORS origins | `http://localhost:5173,http://127.0.0.1:5173` |
| `MAX_UPLOAD_MB` | Maximum audio upload size in MB (up to 25 MB) | `24` |
| `RATE_LIMIT_PER_MINUTE` | Per-IP requests/min limit on `/api/*` (`0` disables) | `30` |
| `ACCESS_PASSCODE` | Optional `X-Access-Key` passcode to restrict public access | `""` |

### Frontend (`frontend/.env`)

| Variable | Description | Default |
| --- | --- | --- |
| `VITE_API_BASE_URL` | Public URL of the FastAPI backend (direct upload; do not proxy through Vercel functions) | `http://localhost:8000` |
| `VITE_ACCESS_KEY` | Optional shared key sent in `X-Access-Key` if `ACCESS_PASSCODE` is set on backend | `""` |
| `VITE_GOOGLE_CLIENT_ID` | Optional Google OAuth 2.0 Web Client ID to enable **Save to Google Docs** (`drive.file` scope) | `""` |

#### Enabling "Save to Google Docs"
1. In Google Cloud Console, enable both the **Google Drive API** and the **Google Docs API**.
2. Create an **OAuth 2.0 Client ID** (Application type: **Web application**).
3. Add your frontend origins to **Authorized JavaScript origins** (e.g., `http://localhost:5173`, `http://127.0.0.1:5175`, and your Vercel URL).
4. Set `VITE_GOOGLE_CLIENT_ID` in `frontend/.env` (and in Vercel Environment Variables).
5. Individual reports save as a native Google Doc, and **Save Master to Google Docs** creates one Master Google Doc with an **Overview & Summary** tab plus a nested **sub-tab for each student**.

## Deployment

### Option 1: Single-Container Docker Hosting (Recommended)

The root [`Dockerfile`](./Dockerfile) builds the React + Vite frontend and serves it directly from the FastAPI backend on a single port (`$PORT`, default `8000`)—no separate Vercel deployment or CORS setup required.

#### Run locally or on any VPS with Docker Compose
1. Ensure `backend/.env` has your `GROQ_API_KEY`.
2. If using **Save to Google Docs**, export `VITE_GOOGLE_CLIENT_ID` in your shell (or a root `.env` file used by Docker Compose):
   ```bash
   VITE_GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com docker compose up --build -d
   ```
3. Open `http://localhost:8000`.

#### Deploy to Google Cloud Run (Single Command)
1. Enable **Cloud Run API** and **Cloud Build API** in your Google Cloud project (`gcloud auth login` and `gcloud config set project YOUR_PROJECT_ID`).
2. Run from the project root:
   ```bash
   gcloud run deploy rsa-studio ^
     --source . ^
     --region asia-south1 ^
     --allow-unauthenticated ^
     --memory 1Gi ^
     --timeout 300 ^
     --set-env-vars "GROQ_API_KEY=gsk_your_key,GOOGLE_CLIENT_ID=your_client_id.apps.googleusercontent.com,MAX_UPLOAD_MB=24,RATE_LIMIT_PER_MINUTE=30"
   ```
3. Copy the resulting `https://rsa-studio-...run.app` URL and add it to Google Cloud Console **OAuth 2.0 Web Client ID → Authorized JavaScript origins**.

#### Deploy the Docker image to Other Cloud Platforms
Works out of the box on **Render (Docker runtime)**, **Railway**, **Fly.io**, or **DigitalOcean App Platform**:
- Point the service to the root `Dockerfile`.
- Set runtime environment variables `GROQ_API_KEY`, `GOOGLE_CLIENT_ID` (or build arg `VITE_GOOGLE_CLIENT_ID`), `RATE_LIMIT_PER_MINUTE=30`, and optional `ACCESS_PASSCODE`.
- Add your live HTTPS URL (e.g. `https://rsa-studio.onrender.com`) to Google Cloud Console **Authorized JavaScript origins** if using Google Docs export.

### Option 2: Split Hosting (Vercel + Render)

- **Frontend (Vercel):** Set the Vercel Root Directory to `frontend`, configure `VITE_API_BASE_URL` to your backend's HTTPS URL, and deploy (`frontend/vercel.json` handles SPA rewrites).
- **Backend (Render / Railway / Cloud VM):** Deploy `backend/` using `backend/render.yaml` or `backend/Procfile`. Set `GROQ_API_KEY` and `FRONTEND_ORIGINS` (your Vercel domain).

> **Security Notice:** RSA Studio intentionally operates without user login. Anyone who knows a publicly deployed URL could invoke the API unless restricted. Before public release, keep `RATE_LIMIT_PER_MINUTE` enabled and optionally configure `ACCESS_PASSCODE` (plus network/WAF restrictions if needed).
# RSA_NxtWave
# RSA_NxtWave
"# RSA_NxtWave" 
