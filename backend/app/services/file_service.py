import io
import os
import tempfile
import time
import uuid
from pathlib import Path
from typing import Optional
from fastapi import UploadFile, HTTPException, status

PROJECT_ROOT = Path(__file__).resolve().parents[3]
UPLOAD_DIR = "uploads/resumes"
DELETED_FILE_MARKER = "ephemeral://deleted"
_DEFAULT_UPLOAD_ROOT = (Path(tempfile.gettempdir()) / "skillora_tmp_resumes").resolve()


def get_upload_root() -> Path:
    """Return the configured storage root without creating it."""
    configured_root = os.getenv("SKILLORA_UPLOAD_ROOT")
    if not configured_root:
        return _DEFAULT_UPLOAD_ROOT
    path = Path(configured_root).expanduser()
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path.resolve()


# Compatibility alias for callers that inspect the default root. Storage
# operations resolve the environment setting dynamically via get_upload_root().
UPLOAD_ROOT = _DEFAULT_UPLOAD_ROOT

ALLOWED_EXTENSIONS = {".pdf", ".docx"}
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
MAX_FILE_SIZE = 2_621_440  # 2.5 MB (2,621,440 bytes)


class ResumeExtractionError(ValueError):
    """Raised when a resume file is missing, corrupted, unsupported, or empty of text."""


class ResumeUnavailableError(ResumeExtractionError):
    """Raised when a temporary resume file is no longer available and must be re-uploaded."""


def validate_resume_text(text: str) -> str:
    """Reject text without sufficient candidate-profile signals, allowing fresh graduates."""
    import re

    normalized = " ".join((text or "").split())
    if len(normalized) < 80:
        raise ResumeExtractionError(
            "This document does not contain enough readable information for resume analysis. Upload a complete resume with your profile, education, skills, projects, or experience."
        )

    tokens = re.findall(r"[A-Za-z][A-Za-z+#.\-/]*", normalized.lower())
    if len(tokens) < 8:
        raise ResumeExtractionError(
            "This document does not contain enough readable information for resume analysis. Upload a complete resume with your profile, education, skills, projects, or experience."
        )

    profile_signals = {
        "resume", "curriculum", "vitae", "experience", "internship", "intern", "education",
        "university", "college", "degree", "bachelor", "master", "student", "graduate",
        "project", "projects", "skills", "skill", "certification", "certifications",
        "employment", "professional", "portfolio", "github", "linkedin", "objective",
        "summary", "developer", "engineer", "analyst", "designer", "worked", "built",
        "created", "developed", "coursework", "gpa", "volunteer",
    }
    signal_count = sum(token in profile_signals for token in tokens)
    if signal_count < 2:
        raise ResumeExtractionError(
            "This document does not appear to contain candidate profile information. Upload a resume with education, skills, projects, certifications, or work experience."
        )
    return text.strip()


def resolve_safe_upload_path(file_path: str) -> Path:
    """Resolve a stored upload path and ensure it resides strictly inside configured storage."""
    if not file_path or file_path == DELETED_FILE_MARKER:
        raise ResumeUnavailableError(
            "Original resume file is no longer available in temporary storage. Please upload your resume again."
        )

    upload_root = get_upload_root()
    candidate = Path(file_path)
    if not candidate.is_absolute():
        candidate = (PROJECT_ROOT / candidate).resolve()
    else:
        candidate = candidate.resolve()
    if candidate != upload_root and upload_root not in candidate.parents:
        raise ResumeExtractionError("Resume file path is outside the allowed upload directory.")
    return candidate


def _validate_magic_bytes(contents: bytes, ext: str) -> None:
    """Verify basic file signature matches the declared extension."""
    if ext == ".pdf":
        if not contents.lstrip().startswith(b"%PDF-"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Corrupted or invalid PDF file signature.",
            )
    elif ext == ".docx":
        if not contents.startswith(b"PK\x03\x04"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Corrupted or invalid DOCX file signature.",
            )


def save_upload_file(file: UploadFile) -> tuple[str, str, str]:
    safe_name = os.path.basename((file.filename or "").strip())
    if not safe_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is required.",
        )

    # 1. Validate Extension
    ext = os.path.splitext(safe_name)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file type. Only PDF and DOCX files are allowed.",
        )

    # 2. Validate Content Type
    if file.content_type and file.content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid MIME type. Only PDF and DOCX documents are accepted.",
        )

    # 3. Read bounded bytes and check file size (prevents unbounded memory buffering)
    contents = file.file.read(MAX_FILE_SIZE + 1)
    file_size = len(contents)
    if file_size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Maximum resume file size is 2.5 MB.",
        )
    if file_size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    # 4. Validate magic bytes
    _validate_magic_bytes(contents, ext)

    # 5. Generate safe unique filename in temporary storage to prevent path traversal & collisions
    upload_root = get_upload_root()
    cleanup_stale_temp_files(upload_root)
    unique_filename = f"{uuid.uuid4()}{ext}"
    resolved_path = (upload_root / unique_filename).resolve()
    stored_path = str(resolved_path)

    # 6. Create storage only when needed, immediately before writing.
    upload_root.mkdir(parents=True, exist_ok=True)
    with open(resolved_path, "wb") as buffer:
        buffer.write(contents)

    return safe_name, stored_path, ext.lstrip(".")


def cleanup_stale_temp_files(upload_root: Optional[Path] = None, max_age_seconds: int = 3600) -> int:
    """Remove abandoned temporary resume files older than max_age_seconds."""
    root = upload_root or get_upload_root()
    if not root.exists() or not root.is_dir():
        return 0
    cutoff = time.time() - max_age_seconds
    removed = 0
    for entry in root.iterdir():
        if entry.is_file():
            try:
                if entry.stat().st_mtime < cutoff:
                    entry.unlink()
                    removed += 1
            except OSError:
                pass
    return removed


def delete_file(file_path: str) -> None:
    try:
        resolved = resolve_safe_upload_path(file_path)
    except ResumeExtractionError:
        return
    if resolved.exists() and resolved.is_file():
        try:
            resolved.unlink()
        except OSError:
            pass


def extract_text_from_pdf_bytes(file_content: bytes) -> str:
    """Extract plain text from PDF bytes using PyMuPDF (fitz) with pdfplumber fallback."""
    if not file_content:
        raise ResumeExtractionError("The uploaded PDF file is empty.")

    text = ""
    try:
        import fitz

        with fitz.open(stream=file_content, filetype="pdf") as pdf:
            if pdf.needs_pass:
                raise ResumeExtractionError("The uploaded PDF is password-protected and cannot be read.")
            text = "\n".join(page.get_text() for page in pdf)
    except ResumeExtractionError:
        raise
    except ImportError:
        try:
            import pdfplumber

            with pdfplumber.open(io.BytesIO(file_content)) as pdf:
                text = "\n".join((page.extract_text() or "") for page in pdf.pages)
        except ImportError:
            raise ResumeExtractionError("PDF processing library is unavailable.") from None
        except Exception as exc:
            err_msg = str(exc).lower()
            if "password" in err_msg or "encrypted" in err_msg:
                raise ResumeExtractionError("The uploaded PDF is password-protected and cannot be read.") from None
            raise ResumeExtractionError("The uploaded PDF is corrupted or unreadable.") from None
    except Exception:
        raise ResumeExtractionError("The uploaded PDF is corrupted or unreadable.") from None

    if not text.strip():
        raise ResumeExtractionError("The uploaded PDF contains no extractable text.")
    return validate_resume_text(text)


def extract_text_from_docx_bytes(file_content: bytes) -> str:
    """Extract plain text from DOCX bytes (paragraphs and tables) using python-docx."""
    if not file_content:
        raise ResumeExtractionError("The uploaded DOCX file is empty.")
    try:
        import docx

        doc = docx.Document(io.BytesIO(file_content))
        text_parts: list[str] = []
        for paragraph in doc.paragraphs:
            if paragraph.text and paragraph.text.strip():
                text_parts.append(paragraph.text.strip())
        for table in doc.tables:
            for row in table.rows:
                row_cells = []
                seen_cells = set()
                for cell in row.cells:
                    cell_id = id(cell._tc)
                    if cell_id in seen_cells:
                        continue
                    seen_cells.add(cell_id)
                    cell_text = cell.text.strip()
                    if cell_text:
                        row_cells.append(cell_text)
                if row_cells:
                    text_parts.append(" | ".join(row_cells))
        text = "\n".join(text_parts)
    except ResumeExtractionError:
        raise
    except ImportError:
        raise ResumeExtractionError("DOCX processing library is unavailable.") from None
    except Exception:
        raise ResumeExtractionError("The uploaded DOCX is corrupted or unreadable.") from None

    if not text.strip():
        raise ResumeExtractionError("The uploaded DOCX contains no extractable text.")
    return validate_resume_text(text)


def extract_text_from_resume_bytes(file_content: bytes, file_type: Optional[str]) -> str:
    """Extract text from resume bytes based on file extension or MIME type."""
    normalized = (file_type or "").lower().strip().lstrip(".")
    if normalized in ("application/pdf", "pdf"):
        return extract_text_from_pdf_bytes(file_content)
    if normalized in (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "docx",
    ):
        return extract_text_from_docx_bytes(file_content)
    raise ResumeExtractionError(f"Unsupported resume file type: {file_type}")


def read_and_extract_resume_text(file_path: str, file_type: Optional[str]) -> str:
    """Safely read a stored resume file from UPLOAD_ROOT and extract its text."""
    resolved = resolve_safe_upload_path(file_path)
    try:
        content = resolved.read_bytes()
    except OSError:
        raise ResumeUnavailableError(
            "Original resume file is no longer available in temporary storage. Please upload your resume again."
        ) from None
    return extract_text_from_resume_bytes(content, file_type)
