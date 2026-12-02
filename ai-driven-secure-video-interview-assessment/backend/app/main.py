import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.db.base import Base
from app.db.session import engine
from app.services.base import registry
from app.services.resume_parser import ResumeParserService
from app.services.job_matching import JobMatchingService
from app.services.question_generation import QuestionGenerationService
from app.services.avatar_service import AvatarService
from app.services.text_analysis import TextAnalysisService
from app.services.audio_analysis import AudioAnalysisService
from app.services.video_analysis import VideoAnalysisService
from app.services.multimodal_inference import MultimodalInferenceService
from app.services.misuse.behavior_analysis_service import BehaviorAnalysisService

configure_logging()
settings = get_settings()
app = FastAPI(title=settings.app_name, version="0.1.0", docs_url="/docs", openapi_url="/openapi.json")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
register_exception_handlers(app)
app.include_router(api_router, prefix="/api/v1")

for module in [ResumeParserService(), JobMatchingService(), QuestionGenerationService(), AvatarService(), TextAnalysisService(), AudioAnalysisService(), VideoAnalysisService(), MultimodalInferenceService(), BehaviorAnalysisService(None)]:
    registry.register(module)

@app.on_event("startup")
def startup():
    if settings.environment == "development":
        Base.metadata.create_all(bind=engine)
    logging.getLogger(__name__).info("%s started", settings.app_name)

try:
    import socketio
    sio = socketio.AsyncServer(async_mode="asgi", cors_allowed_origins=settings.cors_origin_list)

    @sio.event
    async def connect(sid, environ, auth):
        await sio.emit("connected", {"sid": sid}, to=sid)

    @sio.event
    async def interview_event(sid, data):
        await sio.emit("interview_event", data, room=data.get("interview_id"))

    asgi_app = socketio.ASGIApp(sio, other_asgi_app=app)
except Exception:
    asgi_app = app
