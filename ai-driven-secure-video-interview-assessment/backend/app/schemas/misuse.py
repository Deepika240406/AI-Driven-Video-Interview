from pydantic import BaseModel, Field


class BehaviorObservationCreate(BaseModel):
    event_type: str = Field(description="eye_gaze, blink_rate, head_pose, phone_detection, etc.")
    category: str | None = None
    timestamp_seconds: float = 0.0
    duration_seconds: float = 0.0
    measurement_value: float | None = None
    confidence_score: float = Field(default=0.0, ge=0.0, le=1.0)
    screenshot_path: str | None = None
    metadata: dict = Field(default_factory=dict)


class ResponseDelayCreate(BaseModel):
    question_id: int | None = None
    avatar_finished_at_seconds: float = 0.0
    response_started_at_seconds: float


class SpeechConsistencyCreate(BaseModel):
    question_id: int | None = None
    transcript: str = Field(min_length=1)
    timestamp_seconds: float = 0.0


class MisuseEventRead(BaseModel):
    id: int
    interview_id: int
    event_type: str
    category: str
    timestamp_seconds: float
    duration_seconds: float
    measurement_value: float | None
    confidence_score: float
    severity: str
    penalty_points: int
    explanation: str
    screenshot_path: str | None
    video_seek_seconds: float
    event_metadata: dict
    model_config = {"from_attributes": True}


class PenaltyLogRead(BaseModel):
    id: int
    interview_id: int
    misuse_event_id: int
    event_type: str
    penalty_points: int
    severity: str
    explanation: str
    model_config = {"from_attributes": True}


class TimelineRead(BaseModel):
    id: int
    interview_id: int
    metric_name: str
    timestamp_seconds: float
    value: dict
    source: str
    model_config = {"from_attributes": True}


class BTIRead(BaseModel):
    id: int
    interview_id: int
    performance_score: float
    total_penalty_score: int
    bti_score: float
    integrity_level: str
    final_interview_score: float
    event_count: int
    summary: dict
    model_config = {"from_attributes": True}


class ThresholdConfigRead(BaseModel):
    id: int
    key: str
    category: str
    config: dict
    is_active: bool
    description: str | None = None
    model_config = {"from_attributes": True}


class ThresholdConfigUpdate(BaseModel):
    config: dict
    is_active: bool = True
    description: str | None = None


class MisuseAccepted(BaseModel):
    message: str
    queued: bool = True
