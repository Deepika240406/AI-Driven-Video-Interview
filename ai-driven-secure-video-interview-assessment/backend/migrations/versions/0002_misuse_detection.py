"""real time misuse and assistance detection
Revision ID: 0002_misuse_detection
Revises: 0001_initial
Create Date: 2026-07-04
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_misuse_detection"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("misuse_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("interview_id", sa.Integer(), sa.ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("category", sa.String(100), nullable=False),
        sa.Column("timestamp_seconds", sa.Float(), nullable=False, server_default="0"),
        sa.Column("duration_seconds", sa.Float(), nullable=False, server_default="0"),
        sa.Column("measurement_value", sa.Float()),
        sa.Column("confidence_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("severity", sa.String(30), nullable=False, server_default="LOW"),
        sa.Column("penalty_points", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("screenshot_path", sa.Text()),
        sa.Column("video_seek_seconds", sa.Float(), nullable=False, server_default="0"),
        sa.Column("event_metadata", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    for col in ["interview_id", "event_type", "category"]:
        op.create_index(f"ix_misuse_events_{col}", "misuse_events", [col])

    op.create_table("penalty_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("interview_id", sa.Integer(), sa.ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False),
        sa.Column("misuse_event_id", sa.Integer(), sa.ForeignKey("misuse_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("penalty_points", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("severity", sa.String(30), nullable=False, server_default="LOW"),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("applied_by_engine_version", sa.String(50), nullable=False, server_default="penalty-engine-1.0.0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    for col in ["interview_id", "misuse_event_id", "event_type"]:
        op.create_index(f"ix_penalty_logs_{col}", "penalty_logs", [col])

    op.create_table("behavior_timeline",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("interview_id", sa.Integer(), sa.ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False),
        sa.Column("metric_name", sa.String(100), nullable=False),
        sa.Column("timestamp_seconds", sa.Float(), nullable=False, server_default="0"),
        sa.Column("value", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("source", sa.String(100), nullable=False, server_default="realtime_misuse_detection"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_behavior_timeline_interview_id", "behavior_timeline", ["interview_id"])
    op.create_index("ix_behavior_timeline_metric_name", "behavior_timeline", ["metric_name"])

    op.create_table("behavioral_trustworthiness_index",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("interview_id", sa.Integer(), sa.ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("performance_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("total_penalty_score", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("bti_score", sa.Float(), nullable=False, server_default="100"),
        sa.Column("integrity_level", sa.String(50), nullable=False, server_default="Excellent"),
        sa.Column("final_interview_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("event_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("summary", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_behavioral_trustworthiness_index_interview_id", "behavioral_trustworthiness_index", ["interview_id"])

    op.create_table("threshold_configurations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("key", sa.String(120), nullable=False, unique=True),
        sa.Column("category", sa.String(100), nullable=False),
        sa.Column("config", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("updated_by", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("description", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_threshold_configurations_key", "threshold_configurations", ["key"])
    op.create_index("ix_threshold_configurations_category", "threshold_configurations", ["category"])

    op.create_table("captured_screenshots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("interview_id", sa.Integer(), sa.ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False),
        sa.Column("misuse_event_id", sa.Integer(), sa.ForeignKey("misuse_events.id", ondelete="SET NULL")),
        sa.Column("file_path", sa.Text(), nullable=False),
        sa.Column("timestamp_seconds", sa.Float(), nullable=False, server_default="0"),
        sa.Column("bounding_boxes", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("frame_hash", sa.String(128)),
        sa.Column("screenshot_metadata", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_captured_screenshots_interview_id", "captured_screenshots", ["interview_id"])
    op.create_index("ix_captured_screenshots_misuse_event_id", "captured_screenshots", ["misuse_event_id"])

    op.create_table("integrity_reports",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("interview_id", sa.Integer(), sa.ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False),
        sa.Column("bti_id", sa.Integer(), sa.ForeignKey("behavioral_trustworthiness_index.id", ondelete="SET NULL")),
        sa.Column("pdf_path", sa.Text()),
        sa.Column("report_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_integrity_reports_interview_id", "integrity_reports", ["interview_id"])


def downgrade() -> None:
    for table in ["integrity_reports", "captured_screenshots", "threshold_configurations", "behavioral_trustworthiness_index", "behavior_timeline", "penalty_logs", "misuse_events"]:
        op.drop_table(table)
