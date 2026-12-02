from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest, RefreshRequest, RegisterRequest, TokenResponse, UserRead, VerifyEmailRequest
from app.schemas.common import Message
from app.services.auth_service import AuthService

router = APIRouter()

@router.post("/register", response_model=UserRead)
def register(data: RegisterRequest, db: Session = Depends(get_db)):
    return AuthService(db).register(data)

@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    access, refresh, role = AuthService(db).login(data.email, data.password)
    return TokenResponse(access_token=access, refresh_token=refresh, role=role)

@router.post("/refresh", response_model=TokenResponse)
def refresh(data: RefreshRequest, db: Session = Depends(get_db)):
    access, refresh_token, role = AuthService(db).refresh(data.refresh_token)
    return TokenResponse(access_token=access, refresh_token=refresh_token, role=role)

@router.post("/verify-email", response_model=Message)
def verify_email(data: VerifyEmailRequest, db: Session = Depends(get_db)):
    AuthService(db).verify_email(data.token)
    return Message(message="Email verified")

@router.get("/me", response_model=UserRead)
def me(user: User = Depends(get_current_user)):
    return user
