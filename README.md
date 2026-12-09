# Skillora — Discover Your Skills, Define Your Future

AI-powered career readiness, resume analysis, skill-gap detection, personalized learning roadmaps, and interview practice backend built with FastAPI, SQLAlchemy, SQLite or PostgreSQL, and Cloud AI providers (Gemini, Groq, OpenRouter).

## Setup Instructions

1. **Create virtual environment:**
   ```bash
   python -m venv .venv
   ```

2. **Activate virtual environment:**
   - **Windows (PowerShell):**
     ```powershell
     .venv\Scripts\Activate.ps1
     ```
   - **Windows (Command Prompt):**
     ```cmd
     .venv\Scripts\activate
     ```
   - **macOS/Linux:**
     ```bash
     source .venv/bin/activate
     ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables:**
   Copy `.env.example` to `.env` and fill in your `SECRET_KEY`, `AI_PROVIDER` (`gemini`, `groq`, or `openrouter`), and the corresponding API key (`GEMINI_API_KEY`, `GROQ_API_KEY`, or `OPENROUTER_API_KEY`). For PostgreSQL, set `DATABASE_URL` to your connection string; `SKILLORA_DATABASE_URL` is also supported and takes precedence. Without either variable, the backend uses the local `Skillora.db` SQLite file. On startup, the app creates missing tables from its SQLAlchemy models; this does not migrate existing tables. Never commit `.env` or API keys.

5. **Run the backend server:**
   ```bash
   uvicorn backend.app.main:app --reload
   ```

6. **Access Swagger API documentation:**
   - Open your browser at `http://localhost:8000/docs` (ReDoc at `http://localhost:8000/redoc`).

## API Endpoint Groups

- **Health:** `GET /api/health`
- **Authentication & Profile:**
  - `POST /api/auth/register` — Register a student account and initialize profile
  - `POST /api/auth/token` / `POST /api/auth/login` — Authenticate and receive a JWT bearer token
  - `GET /api/auth/me`, `POST /api/auth/logout`
  - `GET /api/profile`, `PUT /api/profile`, `GET /api/profile/{user_id}`, `PUT /api/profile/{user_id}`
- **Resumes:**
  - `POST /api/resumes/upload` — Upload PDF or DOCX resume (max 2.5 MB)
  - `GET /api/resumes`, `GET /api/resumes/{resume_id}`, `GET /api/resumes/{resume_id}/text`, `DELETE /api/resumes/{resume_id}`
- **Job Roles:**
  - `GET /api/jobs`, `GET /api/jobs/{job_id}`, `POST /api/jobs`, `PUT /api/jobs/{job_id}`, `DELETE /api/jobs/{job_id}`
- **AI Analysis & Skill Gaps:**
  - `POST /api/analysis/resume/{resume_id}` — Structured AI resume extraction
  - `POST /api/analysis/job/{job_id}` — Structured AI job description analysis
  - `POST /api/analysis/match/{resume_id}/{job_id}` — Deterministic skill matching + persistence
  - `POST /api/analysis/readiness/{resume_id}/{job_id}` — Full pipeline + Career Readiness score + skill gaps persistence
  - `GET /api/analysis/history`, `GET /api/analysis/{analysis_id}`, `GET /api/analysis/{analysis_id}/skill-gaps`, `GET /api/skill-gaps`
- **Learning Roadmap:**
  - `POST /api/roadmap/generate/{resume_id}/{job_id}` — Generate & persist personalized learning steps
  - `GET /api/roadmap`, `GET /api/roadmap/{user_id}`, `PUT /api/roadmap/step/{roadmap_id}`
- **Interview Practice:**
  - `POST /api/interview/questions` — Generate & save job-specific interview questions
  - `POST /api/interview/answer` — Evaluate answer via AI and persist score & feedback
  - `GET /api/interview/history`, `GET /api/interview/history/{user_id}`, `GET /api/interview/{interview_id}`
- **Student Progress:**
  - `GET /api/progress/summary`, `GET /api/progress/{user_id}/summary` — Real-time aggregated progress from SQLite
  - `GET /api/progress`, `GET /api/progress/{user_id}`, `POST /api/progress`

## Running Tests

```bash
pytest backend/tests backend/app/ai/tests -v
```

Real cloud AI integration tests in `backend/tests/test_real_ai_e2e.py` run automatically when a cloud AI API key is configured in `.env` or environment variables, and are skipped otherwise.
