from concurrent.futures import ThreadPoolExecutor
from app.db.session import SessionLocal
from app.services.misuse.behavior_analysis_service import BehaviorAnalysisService
from app.services.misuse.types import BehaviorObservation


class MisuseWorkerManager:
    """Background worker pool so misuse detection never blocks avatar/question flow."""
    def __init__(self, max_workers: int = 4):
        self.executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="misuse-detector")
        self.active_interviews: set[int] = set()

    def start(self, interview_id: int) -> None:
        self.active_interviews.add(interview_id)

    def stop(self, interview_id: int) -> None:
        self.active_interviews.discard(interview_id)

    def submit_observation(self, obs: BehaviorObservation) -> None:
        self.executor.submit(self._process_observation, obs)

    def submit_frame(self, interview_id: int, frame_path: str, timestamp_seconds: float, metrics: dict) -> None:
        self.executor.submit(self._process_frame, interview_id, frame_path, timestamp_seconds, metrics)

    def submit_audio(self, interview_id: int, audio_path: str | None, timestamp_seconds: float, metrics: dict) -> None:
        self.executor.submit(self._process_audio, interview_id, audio_path, timestamp_seconds, metrics)

    def _process_observation(self, obs: BehaviorObservation) -> None:
        db = SessionLocal()
        try:
            BehaviorAnalysisService(db).process_observation(obs)
        finally:
            db.close()

    def _process_frame(self, interview_id: int, frame_path: str, timestamp_seconds: float, metrics: dict) -> None:
        db = SessionLocal()
        try:
            BehaviorAnalysisService(db).process_frame(interview_id, frame_path, timestamp_seconds, metrics)
        finally:
            db.close()

    def _process_audio(self, interview_id: int, audio_path: str | None, timestamp_seconds: float, metrics: dict) -> None:
        db = SessionLocal()
        try:
            BehaviorAnalysisService(db).process_audio(interview_id, audio_path, timestamp_seconds, metrics)
        finally:
            db.close()


misuse_worker_manager = MisuseWorkerManager()
