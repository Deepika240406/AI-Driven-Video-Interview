from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.api.deps import require_roles
from app.db.session import get_db
from app.models.candidate_profile import CandidateProfile
from app.models.job import JobMatch, JobPosting
from app.models.user import User, UserRole
from app.schemas.job import JobCreate, JobMatchRead, JobRead
from app.services.job_matching import JobMatchingService

router = APIRouter()

@router.post("/", response_model=JobRead)
def create_job(data: JobCreate, db: Session = Depends(get_db), user: User = Depends(require_roles(UserRole.RECRUITER))):
    job = JobPosting(recruiter_id=user.id, **data.model_dump())
    db.add(job); db.commit(); db.refresh(job)
    return job

@router.get("/", response_model=list[JobRead])
def list_jobs(db: Session = Depends(get_db), user: User = Depends(require_roles(UserRole.RECRUITER, UserRole.ADMIN))):
    q = db.query(JobPosting)
    if user.role == UserRole.RECRUITER:
        q = q.filter(JobPosting.recruiter_id == user.id)
    return q.order_by(JobPosting.created_at.desc()).all()

@router.post("/{job_id}/match/{candidate_id}", response_model=JobMatchRead)
def match_job(job_id: int, candidate_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles(UserRole.RECRUITER, UserRole.ADMIN))):
    job = db.query(JobPosting).filter(JobPosting.id == job_id).first()
    if not job or (user.role == UserRole.RECRUITER and job.recruiter_id != user.id):
        raise HTTPException(status_code=404, detail="Job not found")
    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == candidate_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Candidate profile not found")
    result = JobMatchingService().match(profile, job)
    row = JobMatch(job_id=job.id, candidate_id=candidate_id, **result.__dict__)
    db.add(row); db.commit(); db.refresh(row)
    return row
