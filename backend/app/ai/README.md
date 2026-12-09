# Skillora Cloud AI Module Documentation

## Overview
The Skillora Cloud AI module provides robust, modular, and asynchronous-ready integration with top-tier Cloud LLM providers:
1. **Google Gemini** (PRIMARY DEFAULT - using official `google-genai` SDK and `gemini-2.5-flash`)
2. **Groq** (Selectable alternative - using `llama-3.3-70b-versatile`)
3. **OpenRouter** (Selectable alternative - via `httpx` connecting to `anthropic/claude-3.5-sonnet`)

## Architecture & Design
- **Zero Local LLM Dependencies:** All Ollama and local Qwen inference code has been completely removed.
- **Common Provider Interface (`BaseProvider`):** All providers implement a uniform `generate_text` interface returning normalized string responses.
- **Strict Error Handling:** Custom exceptions for `AuthenticationError`, `RateLimitError`, `TimeoutError`, `NetworkError`, and `MalformedResponseError`.
- **No Silent Fallback:** Providers must be explicitly configured or overridden.
- **Gemini as Default:** Google Gemini is the configured default provider; Groq and OpenRouter require explicit selection.

## Configuration & Environment Variables
Configure the AI module in your backend `.env` file:
```env
AI_PROVIDER=gemini
GROQ_API_KEY=your_groq_key
GEMINI_API_KEY=your_gemini_key
OPENROUTER_API_KEY=your_openrouter_key

GROQ_MODEL=llama-3.3-70b-versatile
GEMINI_MODEL=gemini-2.5-flash
OPENROUTER_MODEL=anthropic/claude-3.5-sonnet
```

**Important Security Notes:**
- Never commit `.env` to version control
- API keys must be loaded from environment variables only
- Never expose API keys to frontend or client-side code

## Provider Selection

### Default (Gemini)
```python
from backend.app.ai.services.ai_service import AIService

# Uses default provider (Gemini) from AI_PROVIDER=gemini
result = AIService.analyze_resume(resume_text="...")
```

### Explicit Override
```python
# Override per-request
result = AIService.analyze_resume(resume_text="...", provider_override="groq")
result = AIService.analyze_resume(resume_text="...", provider_override="openrouter")
```

### Via Environment Variable
Set `AI_PROVIDER=groq` or `AI_PROVIDER=openrouter` in `.env` to change the global default.

## API Reference

### AIService Methods

| Method | Description | Input | Output |
|--------|-------------|-------|--------|
| `analyze_resume(resume_text, provider_override?)` | Extract structured info from resume | `str` | `ResumeAnalysisResponse` |
| `analyze_job_description(job_description, job_title, provider_override?)` | Parse job requirements | `str, str` | `JobAnalysisResponse` |
| `match_skills(candidate_skills, required_skills, provider_override?)` | Compare skill sets | `List[str], List[str]` | `SkillMatchingResponse` |
| `evaluate_career_readiness(resume_text, job_description, job_title, provider_override?)` | Score job fit | `str, str, str` | `CareerReadinessResponse` |
| `generate_learning_roadmap(missing_skills, job_title, provider_override?)` | Create learning plan | `List[str], str` | `LearningRoadmapResponse` |
| `generate_interview_questions(job_title, job_description, candidate_skills, num_questions?, provider_override?)` | Generate interview questions | `str, str, List[str], int?` | `InterviewQuestionsResponse` |
| `evaluate_interview_answer(question, candidate_answer, job_title, provider_override?)` | Score interview response | `str, str, str` | `InterviewEvaluationResponse` |

## Usage in FastAPI Backend
```python
from backend.app.ai.services.ai_service import AIService

# Analyze Resume
resume_analysis = AIService.analyze_resume(resume_text="...")

# Match Skills
skill_match = AIService.match_skills(candidate_skills=["Python"], required_skills=["Python", "FastAPI"])

# Generate Interview Questions
questions = AIService.generate_interview_questions(job_title="Software Engineer", job_description="...", candidate_skills=["Python"])
```

## Sample JSON Responses

### ResumeAnalysisResponse
```json
{
  "candidate_profile": "AI Software Engineer with Python and FastAPI experience.",
  "professional_summary": "Motivated developer building scalable career platforms.",
  "technical_skills": ["Python", "FastAPI", "SQLAlchemy", "SQLite"],
  "soft_skills": ["Problem Solving", "Teamwork"],
  "education": ["B.Tech in Computer Science"],
  "work_experience": ["Software Engineer at TechCorp"],
  "internships": [],
  "projects": ["Skillora Career Readiness Platform"],
  "certifications": ["AWS Certified Developer"],
  "achievements": ["Reduced latency by 40%"],
  "missing_or_unclear_information": [],
  "evidence_based_observations": ["Demonstrated proficiency in Python and FastAPI."],
  "raw_analysis_text": "..."
}
```

### SkillMatchingResponse
```json
{
  "match_score": 75.0,
  "strengths": ["Python", "FastAPI"],
  "weaknesses": ["Docker", "Kubernetes"],
  "skill_gaps": [
    {"skill_name": "Docker", "status": "missing", "priority": "high"},
    {"skill_name": "Kubernetes", "status": "missing", "priority": "medium"}
  ]
}
```

### CareerReadinessResponse
```json
{
  "readiness_score": 72.5,
  "overall_assessment": "Good match with some gaps in DevOps skills",
  "strengths": ["Strong Python and FastAPI experience", "AWS certified"],
  "weaknesses": ["Limited containerization experience"],
  "suggestions": ["Learn Docker and Kubernetes", "Practice CI/CD pipelines"],
  "skill_gaps": [
    {"skill_name": "Docker", "status": "missing", "priority": "high"},
    {"skill_name": "Kubernetes", "status": "missing", "priority": "medium"}
  ]
}
```

## Exception Handling
```python
from backend.app.ai.exceptions import (
    AuthenticationError,
    RateLimitError,
    TimeoutError,
    NetworkError,
    MalformedResponseError,
    ProviderError
)

try:
    result = AIService.analyze_resume(resume_text)
except AuthenticationError:
    # Invalid or missing API key
    pass
except RateLimitError:
    # API rate limit exceeded
    pass
except TimeoutError:
    # Request timed out
    pass
except NetworkError:
    # Network connectivity issue
    pass
except MalformedResponseError:
    # Provider returned invalid response
    pass
except ProviderError as e:
    # Other provider errors
    pass
```

## Testing
```bash
# Run all AI module tests
python3 -m pytest backend/app/ai/tests/ -v

# Run integration demo (uses mocked responses)
PYTHONPATH=. python3 backend/app/ai/integration_demo.py
```

## Installation
```bash
# From project root
pip3 install -r requirements.txt

# Requirements include:
# - fastapi==0.115.0
# - uvicorn[standard]==0.32.0
# - pydantic==2.14.4
# - pydantic-settings==2.5.2
# - sqlalchemy==2.0.34
# - python-multipart==0.0.12
# - python-dotenv==1.0.1
# - httpx==0.28.1
# - groq==1.7.0
# - google-genai==3.6.1
# - pytest==8.3.3
# - pytest-asyncio==0.23.7
# - pdfplumber==0.11.11
# - python-docx==1.2.0
```

## Project Structure
```
backend/app/ai/
├── config.py                 # Pydantic settings (API keys, model names)
├── exceptions.py             # Custom exception hierarchy
├── integration_demo.py       # Demo script with mocked responses
├── providers/
│   ├── __init__.py
│   ├── base.py               # Abstract BaseProvider interface
│   ├── factory.py            # ProviderFactory for instantiation
│   ├── gemini_provider.py    # Google Gemini implementation
│   ├── groq_provider.py      # Groq implementation
│   └── openrouter_provider.py # OpenRouter implementation
├── schemas/
│   ├── __init__.py
│   └── ai_schemas.py         # Pydantic models for all AI services
├── services/
│   ├── __init__.py
│   └── ai_service.py         # High-level AI service methods
└── tests/
    ├── __init__.py
    ├── test_providers.py     # Unit tests for providers
    └── test_services.py      # Unit tests for services
```

## Integration with Existing Backend
The AI module is designed to be imported directly into your existing FastAPI backend:

```python
# In your FastAPI route handlers
from backend.app.ai.services.ai_service import AIService
from backend.app.ai.schemas import ResumeAnalysisRequest

@app.post("/api/resume/analyze")
async def analyze_resume(request: ResumeAnalysisRequest):
    result = AIService.analyze_resume(request.resume_text, request.provider_override)
    return result
```

**Note:** The module does not implement authentication, database operations, file upload, or FastAPI endpoints. It provides only the AI provider integration and business logic services.
