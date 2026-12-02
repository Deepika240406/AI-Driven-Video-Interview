from datetime import datetime, timedelta, timezone
from hashlib import sha256
from uuid import uuid4
from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from app.core.config import get_settings
from app.core.security import create_access_token, create_refresh_token, hash_password, verify_password, decode_token
from app.models.user import RefreshToken, User
from app.schemas.auth import RegisterRequest


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()

    def register(self, data: RegisterRequest) -> User:
        existing = self.db.query(User).filter(User.email == data.email.lower()).first()
        if existing:
            raise HTTPException(status_code=409, detail="Email already registered")
        user = User(
            email=data.email.lower(),
            full_name=data.full_name,
            hashed_password=hash_password(data.password),
            role=data.role,
            email_verification_token=uuid4().hex,
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        # Production: send token by email via EmailService.
        return user

    def login(self, email: str, password: str):
        user = self.db.query(User).filter(User.email == email.lower(), User.is_active.is_(True)).first()
        if not user or not verify_password(password, user.hashed_password):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
        user.last_login_at = datetime.now(timezone.utc)
        access = create_access_token(str(user.id), user.role.value)
        refresh = create_refresh_token(str(user.id), user.role.value)
        expires_at = datetime.now(timezone.utc) + timedelta(days=self.settings.refresh_token_expire_days)
        self.db.add(RefreshToken(user_id=user.id, token_hash=self._hash(refresh), expires_at=expires_at))
        self.db.commit()
        return access, refresh, user.role

    def refresh(self, refresh_token: str):
        try:
            payload = decode_token(refresh_token, "refresh")
        except ValueError:
            raise HTTPException(status_code=401, detail="Invalid refresh token")
        token_record = self.db.query(RefreshToken).filter(RefreshToken.token_hash == self._hash(refresh_token), RefreshToken.revoked_at.is_(None)).first()
        if not token_record or token_record.expires_at < datetime.now(timezone.utc):
            raise HTTPException(status_code=401, detail="Expired or revoked refresh token")
        user = self.db.query(User).filter(User.id == int(payload["sub"])).first()
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        return create_access_token(str(user.id), user.role.value), refresh_token, user.role

    def verify_email(self, token: str) -> bool:
        user = self.db.query(User).filter(User.email_verification_token == token).first()
        if not user:
            raise HTTPException(status_code=404, detail="Invalid verification token")
        user.is_email_verified = True
        user.email_verification_token = None
        self.db.commit()
        return True

    @staticmethod
    def _hash(token: str) -> str:
        return sha256(token.encode()).hexdigest()
