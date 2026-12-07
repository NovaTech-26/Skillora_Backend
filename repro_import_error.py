import sys
import os

# Add backend to sys.path
backend_path = os.path.abspath("backend")
if backend_path not in sys.path:
    sys.path.insert(0, backend_path)

try:
    from app.ai.integration import extract_resume_information
    print("Successfully imported extract_resume_information")
except ImportError as e:
    print(f"ImportError: {e}")
except Exception as e:
    print(f"An error occurred: {e}")
