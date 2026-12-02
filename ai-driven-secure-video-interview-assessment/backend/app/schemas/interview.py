from datetime import datetime
from pydantic import BaseModel, Field


class InterviewCreate(BaseModel):
    job_id: int
    candidate_id: int
    scheduled_at: datetime
    duration_minutes: int = Field(default=30, ge=5, le=180)
    max_questions: int = Field(default=15, ge=1, le=15)


class InterviewRead(BaseModel):
    id: int
    job_id: int
    recruiter_id: int
    candidate_id: int
    scheduled_at: datetime
    duration_minutes: int
    max_questions: int
    secure_token: str
    status: str
    current_score: float
    final_score: float | None
    classification: str | None
    model_config = {"from_attributes": True}


class QuestionRead(BaseModel):
    id: int
    sequence_number: int
    question_text: str
    difficulty: str
    avatar_asset_url: str | None = None
    tts_audio_url: str | None = None
    model_config = {"from_attributes": True}


class ResponseCreate(BaseModel):
    question_id: int
    response_type: str = "TEXT"
    transcript: str = Field(min_length=1)
    audio_path: str | None = None
    video_path: str | None = None
    duration_seconds: float = 0.0
    metadata_json: dict = {}


class ResponseRead(BaseModel):
    id: int
    interview_id: int
    question_id: int
    candidate_id: int
    response_type: str
    transcript: str
    duration_seconds: float
    model_config = {"from_attributes": True}
