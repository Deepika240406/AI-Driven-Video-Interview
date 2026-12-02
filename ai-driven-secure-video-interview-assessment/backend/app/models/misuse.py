from sqlalchemy import Boolean, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base, TimestampMixin


class MisuseEvent(Base, TimestampMixin):
    __tablename__ = "misuse_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    interview_id: Mapped[int] = mapped_column(ForeignKey("interviews.id", ondelete="CASCADE"), index=True)
    event_type: Mapped[str] = mapped_column(String(100), index=True)
    category: Mapped[str] = mapped_column(String(100), index=True)
    timestamp_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    measurement_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0)
    severity: Mapped[str] = mapped_column(String(30), default="LOW")
    penalty_points: Mapped[int] = mapped_column(Integer, default=0)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    screenshot_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    video_seek_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    event_metadata: Mapped[dict] = mapped_column(JSON, default=dict)

    interview = relationship("Interview")
    penalties = relationship("PenaltyLog", back_populates="event", cascade="all, delete-orphan")


class PenaltyLog(Base, TimestampMixin):
    __tablename__ = "penalty_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    interview_id: Mapped[int] = mapped_column(ForeignKey("interviews.id", ondelete="CASCADE"), index=True)
    misuse_event_id: Mapped[int] = mapped_column(ForeignKey("misuse_events.id", ondelete="CASCADE"), index=True)
    event_type: Mapped[str] = mapped_column(String(100), index=True)
    penalty_points: Mapped[int] = mapped_column(Integer, default=0)
    severity: Mapped[str] = mapped_column(String(30), default="LOW")
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    applied_by_engine_version: Mapped[str] = mapped_column(String(50), default="penalty-engine-1.0.0")

    interview = relationship("Interview")
    event = relationship("MisuseEvent", back_populates="penalties")


class BehaviorTimeline(Base, TimestampMixin):
    __tablename__ = "behavior_timeline"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    interview_id: Mapped[int] = mapped_column(ForeignKey("interviews.id", ondelete="CASCADE"), index=True)
    metric_name: Mapped[str] = mapped_column(String(100), index=True)
    timestamp_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    value: Mapped[dict] = mapped_column(JSON, default=dict)
    source: Mapped[str] = mapped_column(String(100), default="realtime_misuse_detection")

    interview = relationship("Interview")


class BehavioralTrustworthinessIndex(Base, TimestampMixin):
    __tablename__ = "behavioral_trustworthiness_index"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    interview_id: Mapped[int] = mapped_column(ForeignKey("interviews.id", ondelete="CASCADE"), unique=True, index=True)
    performance_score: Mapped[float] = mapped_column(Float, default=0.0)
    total_penalty_score: Mapped[int] = mapped_column(Integer, default=0)
    bti_score: Mapped[float] = mapped_column(Float, default=100.0)
    integrity_level: Mapped[str] = mapped_column(String(50), default="Excellent")
    final_interview_score: Mapped[float] = mapped_column(Float, default=0.0)
    event_count: Mapped[int] = mapped_column(Integer, default=0)
    summary: Mapped[dict] = mapped_column(JSON, default=dict)

    interview = relationship("Interview")


class ThresholdConfiguration(Base, TimestampMixin):
    __tablename__ = "threshold_configurations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    category: Mapped[str] = mapped_column(String(100), index=True)
    config: Mapped[dict] = mapped_column(JSON, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    updater = relationship("User")


class CapturedScreenshot(Base, TimestampMixin):
    __tablename__ = "captured_screenshots"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    interview_id: Mapped[int] = mapped_column(ForeignKey("interviews.id", ondelete="CASCADE"), index=True)
    misuse_event_id: Mapped[int | None] = mapped_column(ForeignKey("misuse_events.id", ondelete="SET NULL"), nullable=True, index=True)
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    timestamp_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    bounding_boxes: Mapped[list] = mapped_column(JSON, default=list)
    frame_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    screenshot_metadata: Mapped[dict] = mapped_column(JSON, default=dict)

    interview = relationship("Interview")
    event = relationship("MisuseEvent")


class IntegrityReport(Base, TimestampMixin):
    __tablename__ = "integrity_reports"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    interview_id: Mapped[int] = mapped_column(ForeignKey("interviews.id", ondelete="CASCADE"), index=True)
    bti_id: Mapped[int | None] = mapped_column(ForeignKey("behavioral_trustworthiness_index.id", ondelete="SET NULL"), nullable=True)
    pdf_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    report_json: Mapped[dict] = mapped_column(JSON, default=dict)

    interview = relationship("Interview")
    bti = relationship("BehavioralTrustworthinessIndex")
