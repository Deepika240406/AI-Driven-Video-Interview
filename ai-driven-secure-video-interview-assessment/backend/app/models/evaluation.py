from sqlalchemy import Float, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base, TimestampMixin


class EvaluationResult(Base, TimestampMixin):
    __tablename__ = "evaluation_results"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    interview_id: Mapped[int] = mapped_column(ForeignKey("interviews.id", ondelete="CASCADE"), index=True)
    response_id: Mapped[int] = mapped_column(ForeignKey("interview_responses.id", ondelete="CASCADE"), unique=True, index=True)
    text_score: Mapped[float] = mapped_column(Float, default=0.0)
    audio_score: Mapped[float] = mapped_column(Float, default=0.0)
    video_score: Mapped[float] = mapped_column(Float, default=0.0)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0)
    speaking_skills: Mapped[float] = mapped_column(Float, default=0.0)
    answer_quality: Mapped[float] = mapped_column(Float, default=0.0)
    overall_performance_score: Mapped[float] = mapped_column(Float, default=0.0)
    classification: Mapped[str] = mapped_column(String(50), default="Needs Improvement")
    text_features: Mapped[dict] = mapped_column(JSON, default=dict)
    audio_features: Mapped[dict] = mapped_column(JSON, default=dict)
    video_features: Mapped[dict] = mapped_column(JSON, default=dict)
    model_features: Mapped[dict] = mapped_column(JSON, default=dict)

    response = relationship("InterviewResponse")
