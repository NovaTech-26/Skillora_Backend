"""Vercel Python entry point for Skillora FastAPI backend.

This module serves as the WSGI/ASGI entry point for Vercel's Python serverless runtime.
It ensures the FastAPI app is properly initialized with all dependencies available.
"""

import os
import sys
from pathlib import Path

# Ensure the backend directory is in the Python path
BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Load environment variables from .env files before importing the app
# Vercel injects env vars automatically, but we support local .env for development
from dotenv import load_dotenv
for env_path in (PROJECT_ROOT / ".env", BACKEND_DIR / ".env"):
    if env_path.is_file():
        load_dotenv(env_path, override=False)

# Now import the FastAPI application
# This must happen after environment setup so config modules see the right values
from app.main import app

# Vercel requires the app to be available as `app` or `handler`
# For ASGI (FastAPI), export as `app`
__all__ = ["app"]