from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.api.deps import require_roles
from app.db.session import get_db
from app.models.audit import AuditLog, SystemConfig
from app.models.interview import Interview
from app.models.user import User, UserRole
from app.schemas.auth import UserRead

router = APIRouter()

@router.get("/users", response_model=list[UserRead])
def users(db: Session = Depends(get_db), _: User = Depends(require_roles(UserRole.ADMIN))):
    return db.query(User).order_by(User.created_at.desc()).all()

@router.get("/interviews")
def interviews(db: Session = Depends(get_db), _: User = Depends(require_roles(UserRole.ADMIN))):
    return db.query(Interview).order_by(Interview.created_at.desc()).all()

@router.get("/logs")
def logs(db: Session = Depends(get_db), _: User = Depends(require_roles(UserRole.ADMIN))):
    return db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(200).all()

@router.get("/configs")
def configs(db: Session = Depends(get_db), _: User = Depends(require_roles(UserRole.ADMIN))):
    return db.query(SystemConfig).all()
