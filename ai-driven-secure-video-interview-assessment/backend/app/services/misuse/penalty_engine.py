from sqlalchemy.orm import Session
from app.models.misuse import MisuseEvent, PenaltyLog
from app.services.misuse.types import BehaviorObservation, ThresholdDecision


class PenaltyEngine:
    name = "misuse_penalty_engine"
    version = "1.0.0"

    def __init__(self, db: Session):
        self.db = db

    def health(self) -> dict:
        return {"status": "ok", "stores_penalties_separately_from_performance": True}

    def record(self, obs: BehaviorObservation, decision: ThresholdDecision) -> MisuseEvent:
        event = MisuseEvent(
            interview_id=obs.interview_id,
            event_type=decision.event_type,
            category=decision.category,
            timestamp_seconds=obs.timestamp_seconds,
            duration_seconds=decision.duration_seconds or obs.duration_seconds,
            measurement_value=decision.measurement_value,
            confidence_score=decision.confidence_score,
            severity=decision.severity,
            penalty_points=decision.penalty_points,
            explanation=decision.explanation,
            screenshot_path=obs.screenshot_path,
            video_seek_seconds=max(0.0, obs.timestamp_seconds - 2.0),
            event_metadata=decision.metadata | {"threshold_engine_version": "1.0.0"},
        )
        self.db.add(event)
        self.db.flush()
        self.db.add(PenaltyLog(
            interview_id=obs.interview_id,
            misuse_event_id=event.id,
            event_type=decision.event_type,
            penalty_points=decision.penalty_points,
            severity=decision.severity,
            explanation=decision.explanation,
        ))
        self.db.commit()
        self.db.refresh(event)
        return event
