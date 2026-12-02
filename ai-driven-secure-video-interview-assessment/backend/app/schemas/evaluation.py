from pydantic import BaseModel


class EvaluationRead(BaseModel):
    id: int
    interview_id: int
    response_id: int
    text_score: float
    audio_score: float
    video_score: float
    confidence_score: float
    speaking_skills: float
    answer_quality: float
    overall_performance_score: float
    classification: str
    text_features: dict
    audio_features: dict
    video_features: dict
    model_features: dict
    model_config = {"from_attributes": True}
