from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.api.deps import require_roles
from app.db.session import get_db
from app.models.user import User, UserRole
from app.services.dashboard_service import DashboardService

router = APIRouter()

@router.get("/recruiter/interviews/{interview_id}")
def recruiter_interview_dashboard(interview_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles(UserRole.RECRUITER, UserRole.ADMIN))):
    return DashboardService(db).recruiter_interview(interview_id)

@router.get("/admin/summary")
def admin_summary(db: Session = Depends(get_db), _: User = Depends(require_roles(UserRole.ADMIN))):
    from app.models.user import User as U
    from app.models.interview import Interview
    from app.models.job import JobPosting
    return {
        "users": db.query(U).count(),
        "interviews": db.query(Interview).count(),
        "jobs": db.query(JobPosting).count(),
    }
