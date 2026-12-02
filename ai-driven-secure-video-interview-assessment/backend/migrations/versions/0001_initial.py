"""initial schema
Revision ID: 0001_initial
Revises:
Create Date: 2026-07-04
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # PostgreSQL ENUM types are schema-level objects.
    # Create the type safely once, then reuse it without trying to recreate it.
    op.execute("""
    DO $$
    BEGIN
        CREATE TYPE userrole AS ENUM ('RECRUITER', 'CANDIDATE', 'ADMIN');
    EXCEPTION WHEN duplicate_object THEN NULL;
    END $$;
    """)
    user_role = postgresql.ENUM(
        "RECRUITER",
        "CANDIDATE",
        "ADMIN",
        name="userrole",
        create_type=False,
    )

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False, unique=True),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("hashed_password", sa.Text(), nullable=False),
        sa.Column("role", user_role, nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("is_email_verified", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("email_verification_token", sa.String(length=128)),
        sa.Column("last_login_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"])

    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])

    op.create_table(
        "candidate_profiles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("parsed_name", sa.String(length=255)),
        sa.Column("email", sa.String(length=255)),
        sa.Column("phone", sa.String(length=50)),
        sa.Column("resume_file_path", sa.Text()),
        sa.Column("resume_text", sa.Text()),
        sa.Column("summary", sa.Text()),
        sa.Column("education", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("technical_skills", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("programming_languages", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("internships", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("projects", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("certifications", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("work_experience", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("achievements", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("keywords", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("years_experience", sa.Float(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_candidate_profiles_user_id", "candidate_profiles", ["user_id"])

    op.create_table(
        "job_postings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("recruiter_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("department", sa.String(length=255)),
        sa.Column("location", sa.String(length=255)),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("required_skills", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("min_experience_years", sa.Float(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="OPEN"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_job_postings_recruiter_id", "job_postings", ["recruiter_id"])

    op.create_table(
        "job_matches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("job_id", sa.Integer(), sa.ForeignKey("job_postings.id", ondelete="CASCADE"), nullable=False),
        sa.Column("candidate_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("skill_match", sa.Float(), nullable=False, server_default="0"),
        sa.Column("experience_match", sa.Float(), nullable=False, server_default="0"),
        sa.Column("education_match", sa.Float(), nullable=False, server_default="0"),
        sa.Column("certification_match", sa.Float(), nullable=False, server_default="0"),
        sa.Column("overall_match", sa.Float(), nullable=False, server_default="0"),
        sa.Column("explanation", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_job_matches_job_id", "job_matches", ["job_id"])
    op.create_index("ix_job_matches_candidate_id", "job_matches", ["candidate_id"])

    op.create_table(
        "interviews",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("job_id", sa.Integer(), sa.ForeignKey("job_postings.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recruiter_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("candidate_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("max_questions", sa.Integer(), nullable=False, server_default="15"),
        sa.Column("secure_token", sa.String(length=128), nullable=False, unique=True),
        sa.Column("status", sa.String(length=50), nullable=False, server_default="SCHEDULED"),
        sa.Column("current_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("final_score", sa.Float()),
        sa.Column("classification", sa.String(length=50)),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    for idx, col in [("ix_interviews_job_id", "job_id"), ("ix_interviews_recruiter_id", "recruiter_id"), ("ix_interviews_candidate_id", "candidate_id"), ("ix_interviews_secure_token", "secure_token")]:
        op.create_index(idx, "interviews", [col])

    op.create_table(
        "interview_questions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("interview_id", sa.Integer(), sa.ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("difficulty", sa.String(length=50), nullable=False),
        sa.Column("context", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("avatar_asset_url", sa.Text()),
        sa.Column("tts_audio_url", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_interview_questions_interview_id", "interview_questions", ["interview_id"])

    op.create_table(
        "interview_responses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("interview_id", sa.Integer(), sa.ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False),
        sa.Column("question_id", sa.Integer(), sa.ForeignKey("interview_questions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("candidate_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("response_type", sa.String(length=20), nullable=False, server_default="TEXT"),
        sa.Column("transcript", sa.Text(), nullable=False),
        sa.Column("audio_path", sa.Text()),
        sa.Column("video_path", sa.Text()),
        sa.Column("duration_seconds", sa.Float(), nullable=False, server_default="0"),
        sa.Column("metadata_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    for idx, col in [("ix_interview_responses_interview_id", "interview_id"), ("ix_interview_responses_question_id", "question_id"), ("ix_interview_responses_candidate_id", "candidate_id")]:
        op.create_index(idx, "interview_responses", [col])

    op.create_table(
        "evaluation_results",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("interview_id", sa.Integer(), sa.ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False),
        sa.Column("response_id", sa.Integer(), sa.ForeignKey("interview_responses.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("text_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("audio_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("video_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("confidence_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("speaking_skills", sa.Float(), nullable=False, server_default="0"),
        sa.Column("answer_quality", sa.Float(), nullable=False, server_default="0"),
        sa.Column("overall_performance_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("classification", sa.String(length=50), nullable=False, server_default="Needs Improvement"),
        sa.Column("text_features", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("audio_features", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("video_features", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("model_features", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_evaluation_results_interview_id", "evaluation_results", ["interview_id"])
    op.create_index("ix_evaluation_results_response_id", "evaluation_results", ["response_id"])

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("action", sa.String(length=255), nullable=False),
        sa.Column("entity_type", sa.String(length=100)),
        sa.Column("entity_id", sa.String(length=100)),
        sa.Column("details", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("ip_address", sa.String(length=64)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "system_configs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("key", sa.String(length=255), nullable=False, unique=True),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_system_configs_key", "system_configs", ["key"])


def downgrade() -> None:
    for table in [
        "system_configs", "audit_logs", "evaluation_results", "interview_responses", "interview_questions",
        "interviews", "job_matches", "job_postings", "candidate_profiles", "refresh_tokens", "users",
    ]:
        op.drop_table(table)
    sa.Enum(name="userrole").drop(op.get_bind(), checkfirst=True)
