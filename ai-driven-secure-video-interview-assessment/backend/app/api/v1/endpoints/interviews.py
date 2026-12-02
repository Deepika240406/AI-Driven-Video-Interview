from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.interview import Interview
from app.models.user import User, UserRole
from app.schemas.interview import InterviewCreate, InterviewRead, QuestionRead, ResponseCreate, ResponseRead
from app.services.interview_service import InterviewService

router = APIRouter()

@router.post("/", response_model=InterviewRead)
def schedule(data: InterviewCreate, db: Session = Depends(get_db), user: User = Depends(require_roles(UserRole.RECRUITER))):
    return InterviewService(db).schedule(user, data.job_id, data.candidate_id, data.scheduled_at, data.duration_minutes, data.max_questions)

@router.get("/", response_model=list[InterviewRead])
def list_interviews(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = db.query(Interview)
    if user.role == UserRole.RECRUITER:
        q = q.filter(Interview.recruiter_id == user.id)
    elif user.role == UserRole.CANDIDATE:
        q = q.filter(Interview.candidate_id == user.id)
    return q.order_by(Interview.scheduled_at.desc()).all()

@router.get("/link/{secure_token}", response_model=InterviewRead)
def validate_link(secure_token: str, db: Session = Depends(get_db)):
    interview = db.query(Interview).filter(Interview.secure_token == secure_token).first()
    if not interview:
        raise HTTPException(status_code=404, detail="Invalid interview link")
    return interview

@router.post("/{interview_id}/start", response_model=InterviewRead)
def start(interview_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    interview = _get_interview(db, interview_id, user)
    return InterviewService(db).start(interview)

@router.post("/{interview_id}/next-question", response_model=QuestionRead)
def next_question(interview_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    interview = _get_interview(db, interview_id, user)
    return InterviewService(db).next_question(interview)

@router.post("/{interview_id}/responses", response_model=ResponseRead)
def response(interview_id: int, data: ResponseCreate, db: Session = Depends(get_db), user: User = Depends(require_roles(UserRole.CANDIDATE))):
    interview = _get_interview(db, interview_id, user)
    return InterviewService(db).save_response(interview, user, data)

@router.post("/{interview_id}/complete", response_model=InterviewRead)
def complete(interview_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    interview = _get_interview(db, interview_id, user)
    return InterviewService(db).complete(interview)


def _get_interview(db: Session, interview_id: int, user: User) -> Interview:
    interview = db.query(Interview).filter(Interview.id == interview_id).first()
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")
    allowed = user.role == UserRole.ADMIN or interview.recruiter_id == user.id or interview.candidate_id == user.id
    if not allowed:
        raise HTTPException(status_code=403, detail="Not allowed")
    return interview
