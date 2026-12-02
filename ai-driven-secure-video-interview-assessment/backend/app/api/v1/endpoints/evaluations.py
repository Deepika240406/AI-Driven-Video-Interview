from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.evaluation import EvaluationResult
from app.models.interview import Interview, InterviewResponse
from app.models.user import User, UserRole
from app.schemas.evaluation import EvaluationRead
from app.services.interview_service import InterviewService

router = APIRouter()

@router.post("/{response_id}/analyze", response_model=EvaluationRead)
def analyze_response(response_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    response = db.query(InterviewResponse).filter(InterviewResponse.id == response_id).first()
    if not response:
        raise HTTPException(status_code=404, detail="Response not found")
    interview = db.query(Interview).filter(Interview.id == response.interview_id).first()
    if user.role != UserRole.ADMIN and user.id not in {interview.recruiter_id, interview.candidate_id}:
        raise HTTPException(status_code=403, detail="Not allowed")
    existing = db.query(EvaluationResult).filter(EvaluationResult.response_id == response_id).first()
    return existing or InterviewService(db).evaluate_response(response)

@router.get("/interviews/{interview_id}", response_model=list[EvaluationRead])
def interview_evaluations(interview_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    interview = db.query(Interview).filter(Interview.id == interview_id).first()
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")
    if user.role != UserRole.ADMIN and user.id not in {interview.recruiter_id, interview.candidate_id}:
        raise HTTPException(status_code=403, detail="Not allowed")
    if user.role == UserRole.CANDIDATE:
        raise HTTPException(status_code=403, detail="Candidates cannot view evaluation scores")
    return db.query(EvaluationResult).filter(EvaluationResult.interview_id == interview_id).all()
