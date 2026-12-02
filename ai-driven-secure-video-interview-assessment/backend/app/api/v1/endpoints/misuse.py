import json
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, Response
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.interview import Interview
from app.models.misuse import BehavioralTrustworthinessIndex, MisuseEvent, PenaltyLog, ThresholdConfiguration
from app.models.user import User, UserRole
from app.schemas.misuse import BehaviorObservationCreate, BTIRead, MisuseAccepted, MisuseEventRead, PenaltyLogRead, ResponseDelayCreate, SpeechConsistencyCreate, ThresholdConfigRead, ThresholdConfigUpdate
from app.services.misuse.behavior_analysis_service import BehaviorAnalysisService, save_upload_bytes
from app.services.misuse.bti_engine import BTIEngine
from app.services.misuse.dashboard_service import IntegrityDashboardService
from app.services.misuse.realtime_worker import misuse_worker_manager
from app.services.misuse.reporting_service import IntegrityReportingService
from app.services.misuse.speech_consistency import SpeechConsistencyService
from app.services.misuse.threshold_engine import ThresholdEngine
from app.services.misuse.types import BehaviorObservation

router = APIRouter()

@router.post("/interviews/{interview_id}/sessions/start", response_model=MisuseAccepted)
def start_session(interview_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _authorize_interview(db, interview_id, user, allow_candidate=True)
    misuse_worker_manager.start(interview_id)
    return MisuseAccepted(message="Interview session started")

@router.post("/interviews/{interview_id}/sessions/stop")
def stop_session(interview_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _authorize_interview(db, interview_id, user, allow_candidate=True)
    misuse_worker_manager.stop(interview_id)
    bti = BTIEngine(db).compute(interview_id)
    if user.role == UserRole.CANDIDATE:
        return MisuseAccepted(message="Interview session completed")
    return bti

@router.post("/interviews/{interview_id}/observations", response_model=MisuseAccepted)
def submit_observation(interview_id: int, data: BehaviorObservationCreate, background: bool = True, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _authorize_interview(db, interview_id, user, allow_candidate=True)
    obs = BehaviorObservation(interview_id, data.event_type, data.category or data.event_type, data.timestamp_seconds, data.duration_seconds, data.measurement_value, data.confidence_score, data.screenshot_path, data.metadata)
    if background:
        misuse_worker_manager.submit_observation(obs)
    else:
        BehaviorAnalysisService(db).process_observation(obs)
    return MisuseAccepted(message="Observation accepted")

@router.post("/interviews/{interview_id}/frames", response_model=MisuseAccepted)
def submit_frame(interview_id: int, file: UploadFile = File(...), timestamp_seconds: float = Form(0.0), metrics_json: str = Form("{}"), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _authorize_interview(db, interview_id, user, allow_candidate=True)
    metrics = json.loads(metrics_json or "{}")
    path = save_upload_bytes(interview_id, file.filename or "frame.jpg", file.file.read(), "misuse_frames")
    misuse_worker_manager.submit_frame(interview_id, path, timestamp_seconds, metrics)
    return MisuseAccepted(message="Frame queued for real-time misuse analysis")

@router.post("/interviews/{interview_id}/audio", response_model=MisuseAccepted)
def submit_audio(interview_id: int, file: UploadFile | None = File(None), timestamp_seconds: float = Form(0.0), metrics_json: str = Form("{}"), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _authorize_interview(db, interview_id, user, allow_candidate=True)
    metrics = json.loads(metrics_json or "{}")
    path = save_upload_bytes(interview_id, file.filename or "audio.wav", file.file.read(), "misuse_audio") if file else None
    misuse_worker_manager.submit_audio(interview_id, path, timestamp_seconds, metrics)
    return MisuseAccepted(message="Audio queued for real-time misuse analysis")

@router.post("/interviews/{interview_id}/response-delay", response_model=MisuseAccepted)
def response_delay(interview_id: int, data: ResponseDelayCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _authorize_interview(db, interview_id, user, allow_candidate=True)
    delay = data.response_started_at_seconds - data.avatar_finished_at_seconds
    BehaviorAnalysisService(db).process_response_delay(interview_id, data.response_started_at_seconds, delay, data.question_id)
    return MisuseAccepted(message="Response latency recorded")

@router.post("/interviews/{interview_id}/speech-consistency", response_model=MisuseAccepted)
def speech_consistency(interview_id: int, data: SpeechConsistencyCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _authorize_interview(db, interview_id, user, allow_candidate=True)
    SpeechConsistencyService(db).analyze_transcript(interview_id, data.transcript, data.timestamp_seconds, data.question_id)
    return MisuseAccepted(message="Speech consistency observation recorded")

@router.get("/interviews/{interview_id}/events", response_model=list[MisuseEventRead])
def events(interview_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles(UserRole.RECRUITER, UserRole.ADMIN))):
    _authorize_interview(db, interview_id, user)
    return db.query(MisuseEvent).filter(MisuseEvent.interview_id == interview_id).order_by(MisuseEvent.timestamp_seconds).all()

@router.get("/interviews/{interview_id}/penalties", response_model=list[PenaltyLogRead])
def penalties(interview_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles(UserRole.RECRUITER, UserRole.ADMIN))):
    _authorize_interview(db, interview_id, user)
    return db.query(PenaltyLog).filter(PenaltyLog.interview_id == interview_id).all()

@router.get("/interviews/{interview_id}/bti", response_model=BTIRead)
def bti(interview_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles(UserRole.RECRUITER, UserRole.ADMIN))):
    _authorize_interview(db, interview_id, user)
    return db.query(BehavioralTrustworthinessIndex).filter(BehavioralTrustworthinessIndex.interview_id == interview_id).first() or BTIEngine(db).compute(interview_id)

@router.get("/interviews/{interview_id}/dashboard")
def dashboard(interview_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles(UserRole.RECRUITER, UserRole.ADMIN))):
    _authorize_interview(db, interview_id, user)
    return IntegrityDashboardService(db).dashboard(interview_id)

@router.get("/interviews/{interview_id}/report/pdf")
def report_pdf(interview_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles(UserRole.RECRUITER, UserRole.ADMIN))):
    _authorize_interview(db, interview_id, user)
    content = IntegrityReportingService(db).pdf(interview_id)
    return Response(content, media_type="application/pdf", headers={"Content-Disposition": f"attachment; filename=interview-{interview_id}-integrity-report.pdf"})

@router.get("/thresholds", response_model=list[ThresholdConfigRead])
def thresholds(db: Session = Depends(get_db), _: User = Depends(require_roles(UserRole.ADMIN))):
    rows = db.query(ThresholdConfiguration).order_by(ThresholdConfiguration.key).all()
    if rows:
        return rows
    engine = ThresholdEngine(db)
    created = []
    for key, config in engine.defaults.items():
        created.append(engine.upsert(key, key, config, description="Default configurable misuse threshold"))
    return created

@router.put("/thresholds/{key}", response_model=ThresholdConfigRead)
def update_threshold(key: str, data: ThresholdConfigUpdate, db: Session = Depends(get_db), user: User = Depends(require_roles(UserRole.ADMIN))):
    return ThresholdEngine(db).upsert(key, key, data.config, user.id, data.description)


def _authorize_interview(db: Session, interview_id: int, user: User, allow_candidate: bool = False) -> Interview:
    interview = db.query(Interview).filter(Interview.id == interview_id).first()
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")
    if user.role == UserRole.ADMIN or interview.recruiter_id == user.id or (allow_candidate and interview.candidate_id == user.id):
        return interview
    raise HTTPException(status_code=403, detail="Not allowed")
