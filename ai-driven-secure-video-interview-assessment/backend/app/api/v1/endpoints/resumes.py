from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, require_roles
from app.core.config import get_settings
from app.db.session import get_db
from app.models.candidate_profile import CandidateProfile
from app.models.user import User, UserRole
from app.schemas.resume import CandidateProfileRead, ResumeParseResponse
from app.services.resume_parser import ResumeParserService

router = APIRouter()

@router.post("/upload", response_model=ResumeParseResponse)
def upload_resume(file: UploadFile = File(...), db: Session = Depends(get_db), user: User = Depends(require_roles(UserRole.CANDIDATE))):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".pdf", ".docx"}:
        raise HTTPException(status_code=400, detail="Only PDF/DOCX files are allowed")
    upload_dir = Path(get_settings().upload_dir); upload_dir.mkdir(parents=True, exist_ok=True)
    path = upload_dir / f"candidate_{user.id}_{file.filename}"
    path.write_bytes(file.file.read())
    parsed = ResumeParserService().parse(str(path))
    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first() or CandidateProfile(user_id=user.id)
    for key, value in parsed.items():
        setattr(profile, key, value)
    profile.resume_file_path = str(path)
    db.add(profile); db.commit(); db.refresh(profile)
    return ResumeParseResponse(profile=profile, raw_text_preview=(profile.resume_text or "")[:1000])

@router.get("/me", response_model=CandidateProfileRead)
def my_profile(db: Session = Depends(get_db), user: User = Depends(require_roles(UserRole.CANDIDATE))):
    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    return profile

@router.get("/candidates")
def list_candidates(db: Session = Depends(get_db), _: User = Depends(require_roles(UserRole.RECRUITER, UserRole.ADMIN))):
    candidates = db.query(User).filter(User.role == UserRole.CANDIDATE, User.is_active.is_(True)).order_by(User.id.asc()).all()
    rows = []
    for candidate in candidates:
        profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == candidate.id).first()
        rows.append({
            "id": candidate.id,
            "email": candidate.email,
            "full_name": candidate.full_name,
            "has_resume": bool(profile and profile.resume_text),
            "parsed_name": profile.parsed_name if profile else None,
            "skills": profile.technical_skills if profile else [],
            "resume_summary": profile.summary if profile else None,
        })
    return rows

@router.get("/{candidate_id}", response_model=CandidateProfileRead)
def candidate_profile(candidate_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles(UserRole.RECRUITER, UserRole.ADMIN))):
    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == candidate_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    return profile
