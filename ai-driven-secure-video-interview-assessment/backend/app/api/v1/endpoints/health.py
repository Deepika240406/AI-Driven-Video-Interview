from fastapi import APIRouter
from app.services.base import registry

router = APIRouter()

@router.get("")
def health():
    return {"status": "ok", "service": "AI-Driven Secure Video Interview Assessment", "ai_modules": registry.health()}
