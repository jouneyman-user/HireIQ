import os
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.resume import Resume
from app.services.resume_parser import ResumeParseError, extract_text

UPLOAD_DIR = "uploads/resumes"
# DOCX content-type: application/vnd.openxmlformats-officedocument.wordprocessingml.document
ALLOWED_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain",
}
MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MB

# Defence-in-depth: create upload directory if migration hasn't run yet
os.makedirs(UPLOAD_DIR, exist_ok=True)

router = APIRouter(prefix="/resumes", tags=["resumes"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _to_dict(resume: Resume, extraction_warning: str | None = None) -> dict:
    """Serialise a resume for API responses.

    Never includes the full extracted_text — only its length (#40).
    """
    data = {
        "id": resume.id,
        "candidate_name": resume.candidate_name,
        "candidate_email": resume.candidate_email,
        "original_filename": resume.original_filename,
        "stored_filename": resume.stored_filename,
        "content_type": resume.content_type,
        "file_size_bytes": resume.file_size_bytes,
        "uploaded_at": resume.uploaded_at.isoformat() if resume.uploaded_at else None,
        "text_length": len(resume.extracted_text) if resume.extracted_text else 0,
    }
    if extraction_warning is not None:
        data["extraction_warning"] = extraction_warning
    return data


@router.post("/", status_code=201)
async def upload_resume(
    candidate_name: str = Form(...),
    candidate_email: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=415, detail="Only PDF, DOCX and TXT files are accepted.")

    contents = await file.read()
    if len(contents) == 0:
        raise HTTPException(status_code=422, detail="The file is empty.")
    if len(contents) > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds 10 MB limit.")

    ext = os.path.splitext(file.filename or "")[1].lower() or ".bin"
    stored_name = f"{uuid.uuid4()}{ext}"
    dest = os.path.join(UPLOAD_DIR, stored_name)

    with open(dest, "wb") as f:
        f.write(contents)

    # Best-effort text extraction (#40): a failure never blocks the upload.
    extracted_text = None
    extraction_warning = None
    try:
        text = extract_text(contents, file.content_type)
        if text.strip():
            extracted_text = text
        else:
            if file.content_type == "application/pdf":
                extraction_warning = "PDF contains no extractable text (is it a scan?)"
            else:
                extraction_warning = "TXT file contains no text (only whitespace?)"
    except ResumeParseError as exc:
        extraction_warning = str(exc)

    resume = Resume(
        candidate_name=candidate_name,
        candidate_email=candidate_email,
        original_filename=file.filename or stored_name,
        stored_filename=stored_name,
        content_type=file.content_type,
        file_size_bytes=len(contents),
        uploaded_at=datetime.utcnow(),
        extracted_text=extracted_text,
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    return _to_dict(resume, extraction_warning=extraction_warning)


@router.get("/")
def list_resumes(
    limit: int | None = Query(None, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(Resume).order_by(Resume.uploaded_at.desc())
    if limit is not None:
        query = query.limit(limit)
    resumes = query.all()
    return [_to_dict(resume) for resume in resumes]


@router.get("/{resume_id}")
def get_resume(resume_id: int, db: Session = Depends(get_db)):
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found.")
    return _to_dict(resume)