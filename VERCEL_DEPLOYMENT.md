# Skillora Vercel Deployment Guide

## Architecture Overview

**Monorepo with separate deployments:**
- **Frontend**: React + Vite deployed as Vercel Static Site (or Framework: Vite)
- **Backend**: FastAPI deployed as Vercel Serverless Function (Python 3.11)
- **Database**: Neon PostgreSQL (external, no changes required)
- **AI**: Gemini (google-genai) - already configured in `.env`

---

## Required Vercel Environment Variables

### Backend Project (Separate Vercel Project)

| Variable | Description | Example |
|----------|-------------|---------|
| `DATABASE_URL` | Neon PostgreSQL connection string | `postgresql://user:pass@ep-xxx-pooler.region.aws.neon.tech/neondb?sslmode=require` |
| `SECRET_KEY` | JWT signing secret (32+ chars, generate with `openssl rand -base64 32`) | `abc123...` |
| `GEMINI_API_KEY` | Google Gemini API key | `AIzaSy...` |
| `AI_PROVIDER` | AI provider to use | `gemini` |
| `GEMINI_MODEL` | Gemini model name | `gemini-3.8-flash` |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins | `https://your-frontend.vercel.app` |
| `FRONTEND_URL` | Alternative CORS origin (fallback) | `https://your-frontend.vercel.app` |
| `SKILLORA_UPLOAD_ROOT` | Temp file storage for resume uploads | `/tmp/skillora_resumes` |
| `SKILLORA_AUTO_CREATE_TABLES` | Disable for Neon (schema managed externally) | `false` |
| `SKILLORA_PG_POOL_SIZE` | Connection pool size (serverless-optimized) | `5` |
| `SKILLORA_PG_MAX_OVERFLOW` | Pool overflow | `2` |
| `SKILLORA_PG_POOL_RECYCLE` | Recycle connections (seconds) | `300` |
| `SKILLORA_PG_SSLMODE` | SSL mode for Neon | `require` |
| `SKILLORA_PG_CONNECT_TIMEOUT` | Connection timeout (seconds) | `10` |
| `VERCEL` | Auto-set by Vercel (enables production mode) | `1` |

### Frontend Project (Separate Vercel Project)

| Variable | Description | Example |
|----------|-------------|---------|
| `VITE_API_BASE_URL` | Backend API base URL | `https://your-backend.vercel.app` |

---

## Deployment Steps

### 1. Deploy Backend First

```bash
# In Vercel Dashboard:
# 1. Create new project → Import repository
# 2. Set Root Directory to: backend/
# 3. Framework Preset: Other
# 4. Build Command: (leave empty - no build step for Python)
# 5. Output Directory: (leave empty)
# 6. Install Command: pip install -r requirements.txt
# 7. Add all environment variables from table above
# 8. Deploy
```

### 2. Deploy Frontend

```bash
# In Vercel Dashboard:
# 1. Create new project → Import SAME repository
# 2. Set Root Directory to: (repository root)
# 3. Framework Preset: Vite
# 3. Build Command: npm run build
# 4. Output Directory: dist
# 5. Install Command: npm ci --legacy-peer-deps
# 6. Add VITE_API_BASE_URL = your backend Vercel URL
# 7. Deploy
```

### 3. Configure CORS

After both deployments:
1. Copy frontend URL (e.g., `https://skillora-frontend.vercel.app`)
2. Update backend `CORS_ORIGINS` and `FRONTEND_URL` with this value
3. Redeploy backend

---

## Files Created/Modified

### New Files
- `vercel.json` - Vercel deployment configuration
- `backend/vercel_entry.py` - Python entry point for Vercel serverless
- `backend/requirements.txt` - Python dependencies for backend
- `VERCEL_DEPLOYMENT.md` - This guide

### Modified Files
- `.env.example` - Added serverless-specific variables
- `.vercelignore` - Already exists, excludes node_modules, .venv, uploads, etc.

---

## Key Configuration Details

### Python Runtime
- **Runtime**: Python 3.11 (specified in vercel.json)
- **Entry Point**: `backend/vercel_entry.py` exports `app`
- **Max Duration**: 60 seconds (Vercel Pro) / 30 seconds (Hobby)
- **Memory**: 1024 MB

### Database Connection Pooling (Neon)
The `db_config.py` already handles serverless-optimized pooling:
- `pool_pre_ping: True` - Discards stale connections
- `pool_recycle: 300` - Recycles before Neon's idle timeout
- `pool_size: 5` / `max_overflow: 2` - Conservative for serverless
- `sslmode: require` - Enforced for Neon

### Resume Upload (2.5 MB Limit)
- Already enforced in `file_service.py`: `MAX_FILE_SIZE = 2_621_440`
- Uses temp directory (`/tmp/skillora_resumes`) which is writable in Vercel
- Files cleaned up after processing (ephemeral storage)

### CORS Configuration
- Handled in `main.py` via `resolve_cors_origins()`
- Reads from `CORS_ORIGINS`, `ALLOWED_ORIGINS`, `FRONTEND_URL`, `APP_URL`
- In production, requires explicit origins (no wildcards)

---

## Local Verification

### Test Backend Locally (Simulated Serverless)
```bash
cd backend
export SKILLORA_UPLOAD_ROOT="/tmp/skillora_resumes"
export DATABASE_URL="your-neon-url"
export SECRET_KEY="your-secret"
export GEMINI_API_KEY="your-key"
export AI_PROVIDER="gemini"
export GEMINI_MODEL="gemini-3.8-flash"
export CORS_ORIGINS="http://localhost:5173"
export SKILLORA_AUTO_CREATE_TABLES="false"
python -m uvicorn vercel_entry:app --reload --port 8000
```

### Test Frontend Locally
```bash
cd ..
export VITE_API_BASE_URL="http://localhost:8000"
npm run dev
```

---

## Bundle Size Check

### Python Dependencies (approximate sizes)
- fastapi + uvicorn: ~15 MB
- sqlalchemy + psycopg2: ~10 MB
- pydantic: ~5 MB
- google-genai: ~8 MB
- PyMuPDF: ~20 MB (largest)
- python-docx: ~5 MB
- **Total: ~63 MB** (well under Vercel's 250 MB limit)

### Frontend Build
```bash
npm run build
# Check dist/ size - should be < 50 MB for typical React apps
```

---

## Remaining Blockers

| Blocker | Status | Resolution |
|---------|--------|------------|
| Peer dependency conflict (npm) | ⚠️ Open | Use `--legacy-peer-deps` in install command |
| PyMuPDF native binary | ✅ Verified | Available on Linux (Vercel runtime) |
| psycopg2-binary on serverless | ✅ Verified | Pre-compiled wheel works |
| 60s function timeout | ✅ Configured | `maxDuration: 60` in vercel.json |
| Temp file storage | ✅ Configured | `SKILLORA_UPLOAD_ROOT=/tmp/skillora_resumes` |
| CORS for separate deployments | ✅ Configured | `CORS_ORIGINS` env var |
| Neon pool settings | ✅ Configured | `db_config.py` serverless defaults |

---

## Deployment Checklist

- [ ] Backend deployed to Vercel with all env vars
- [ ] Frontend deployed to Vercel with `VITE_API_BASE_URL`
- [ ] Backend `CORS_ORIGINS` updated with frontend URL
- [ ] Backend redeployed after CORS update
- [ ] Test health endpoint: `GET https://backend.vercel.app/api/health`
- [ ] Test auth flow: register → login → profile
- [ ] Test resume upload (PDF/DOCX, < 2.5 MB)
- [ ] Test AI analysis endpoints
- [ ] Verify Neon connections work (no pool exhaustion)
- [ ] Monitor Vercel function logs for errors

---

## Notes

- **Do not commit `.env`** - Only `.env.example` is tracked
- **Neon schema** - Managed externally, no `create_all` in production
- **AI Provider** - Currently Gemini (google-genai), do not change
- **No external file storage** - Uses `/tmp` ephemeral storage
- **Vercel ignores** - `.vercelignore` excludes uploads, venv, cache