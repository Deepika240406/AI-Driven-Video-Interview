from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session
from app.api.deps import require_roles
from app.db.session import get_db
from app.models.user import User, UserRole
from app.services.reporting_service import ReportingService

router = APIRouter()

@router.get("/interviews/{interview_id}/pdf")
def interview_pdf(interview_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles(UserRole.RECRUITER, UserRole.ADMIN))):
    content = ReportingService(db).interview_pdf(interview_id)
    return Response(content, media_type="application/pdf", headers={"Content-Disposition": f"attachment; filename=interview-{interview_id}-report.pdf"})
