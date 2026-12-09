import io
import tempfile
from pathlib import Path

import pytest
from fastapi import UploadFile

from backend.app.services import file_service


def _minimal_pdf(
    text: str = (
        "Alex Morgan Resume. Education: Bachelor of Computer Science, 2024. "
        "Projects: Built a web application using Python and React. "
        "Skills: software development, databases, and communication."
    )
) -> bytes:
    stream = f"BT\n/F1 12 Tf\n72 720 Td\n({text}) Tj\nET\n".encode("latin-1")
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        f"4 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("latin-1")
        + stream
        + b"endstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    output = io.BytesIO()
    output.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(output.tell())
        output.write(obj)
    xref_offset = output.tell()
    output.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for offset in offsets[1:]:
        output.write(f"{offset:010d} 00000 n \n".encode("latin-1"))
    output.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n".encode("latin-1")
    )
    return output.getvalue()


def _upload_pdf(contents: bytes | None = None) -> UploadFile:
    return UploadFile(
        filename="synthetic-resume.pdf",
        file=io.BytesIO(contents or _minimal_pdf()),
        headers={"content-type": "application/pdf"},
    )


def test_default_upload_root_is_temp_directory(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SKILLORA_UPLOAD_ROOT", raising=False)

    expected = (Path(tempfile.gettempdir()) / "skillora_tmp_resumes").resolve()
    assert file_service.get_upload_root() == expected


def test_custom_root_upload_retrieval_and_delete_are_isolated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    temporary_root = tmp_path / "isolated-resumes"
    monkeypatch.setenv("SKILLORA_UPLOAD_ROOT", str(temporary_root))
    production_sentinel = file_service._DEFAULT_UPLOAD_ROOT / "sentinel-do-not-touch.pdf"
    sentinel_preexisted = production_sentinel.exists()

    _, stored_path, file_type = file_service.save_upload_file(_upload_pdf())

    stored_file = Path(stored_path)
    assert stored_file.is_absolute()
    assert stored_file.parent == temporary_root.resolve()
    assert stored_file.is_file()
    assert not sentinel_preexisted or production_sentinel.exists()
    extracted_text = file_service.read_and_extract_resume_text(stored_path, file_type)
    assert "Alex Morgan Resume" in extracted_text
    assert "Bachelor of Computer Science" in extracted_text

    file_service.delete_file(stored_path)

    assert not stored_file.exists()
    assert not sentinel_preexisted or production_sentinel.exists()


def test_custom_root_delete_rejects_production_upload_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    temporary_root = tmp_path / "isolated-resumes"
    monkeypatch.setenv("SKILLORA_UPLOAD_ROOT", str(temporary_root))
    production_sentinel = file_service._DEFAULT_UPLOAD_ROOT / "sentinel-do-not-touch.pdf"
    sentinel_preexisted = production_sentinel.exists()

    file_service.delete_file(f"{file_service.UPLOAD_DIR}/sentinel-do-not-touch.pdf")

    assert not sentinel_preexisted or production_sentinel.exists()
    assert not temporary_root.exists()
