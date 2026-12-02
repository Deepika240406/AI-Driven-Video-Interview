from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from fastapi import HTTPException
from app.core.security import make_secure_token
from app.db.session import SessionLocal
from app.models.interview import Interview, InterviewQuestion, InterviewResponse, InterviewStatus
from app.models.evaluation import EvaluationResult
from app.models.job import JobPosting
from app.models.candidate_profile import CandidateProfile
from app.models.user import User
from app.services.question_generation import QuestionGenerationService
from app.services.avatar_service import AvatarService
from app.services.text_analysis import TextAnalysisService
from app.services.audio_analysis import AudioAnalysisService
from app.services.video_analysis import VideoAnalysisService
from app.services.multimodal_inference import MultimodalInferenceService

# Keeps candidate experience fast: answer save returns immediately and scoring runs behind the scenes.
evaluation_executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="interview-evaluator")


def evaluate_response_background(response_id: int) -> None:
    db = SessionLocal()
    try:
        response = db.query(InterviewResponse).filter(InterviewResponse.id == response_id).first()
        if response and not db.query(EvaluationResult).filter(EvaluationResult.response_id == response_id).first():
            InterviewService(db).evaluate_response(response)
    except Exception as exc:
        # Production: replace with structured logging/audit row.
        print(f"Background evaluation failed for response {response_id}: {exc}")
    finally:
        db.close()


class InterviewService:
    def __init__(self, db: Session):
        self.db = db
        self.question_generator = QuestionGenerationService()
        self.avatar_service = AvatarService()
        self.text_analysis = TextAnalysisService()
        self.audio_analysis = AudioAnalysisService()
        self.video_analysis = VideoAnalysisService()
        self.fusion = MultimodalInferenceService()

    def schedule(self, recruiter: User, job_id: int, candidate_id: int, scheduled_at, duration_minutes: int, max_questions: int) -> Interview:
        job = self.db.query(JobPosting).filter(JobPosting.id == job_id, JobPosting.recruiter_id == recruiter.id).first()
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        interview = Interview(
            job_id=job_id,
            recruiter_id=recruiter.id,
            candidate_id=candidate_id,
            scheduled_at=scheduled_at,
            duration_minutes=duration_minutes,
            max_questions=min(max_questions, 15),
            secure_token=make_secure_token(),
        )
        self.db.add(interview)
        self.db.commit()
        self.db.refresh(interview)
        return interview

    def start(self, interview: Interview) -> Interview:
        interview.status = InterviewStatus.IN_PROGRESS.value
        interview.started_at = datetime.now(timezone.utc)
        self.db.commit()
        return interview

    def next_question(self, interview: Interview) -> InterviewQuestion:
        if len(interview.questions) >= interview.max_questions:
            raise HTTPException(status_code=400, detail="Maximum questions reached")
        profile = self.db.query(CandidateProfile).filter(CandidateProfile.user_id == interview.candidate_id).first()
        job = self.db.query(JobPosting).filter(JobPosting.id == interview.job_id).first()
        if not profile or not job:
            raise HTTPException(status_code=404, detail="Candidate profile or job not found")
        previous_answers = [r.transcript for q in interview.questions for r in q.responses]
        generated = self.question_generator.generate(profile, job, previous_answers, interview.current_score, len(interview.questions) + 1)
        assets = self.avatar_service.render_question(generated.text)
        question = InterviewQuestion(
            interview_id=interview.id,
            sequence_number=len(interview.questions) + 1,
            question_text=generated.text,
            difficulty=generated.difficulty,
            context=generated.context,
            avatar_asset_url=assets.avatar_asset_url,
            tts_audio_url=assets.tts_audio_url,
        )
        self.db.add(question)
        self.db.commit()
        self.db.refresh(question)
        return question

    def save_response(self, interview: Interview, candidate: User, data) -> InterviewResponse:
        if candidate.id != interview.candidate_id:
            raise HTTPException(status_code=403, detail="Not your interview")
        response = InterviewResponse(interview_id=interview.id, candidate_id=candidate.id, **data.model_dump())
        self.db.add(response)
        self.db.commit()
        self.db.refresh(response)
        # Do not block the candidate while AI scoring runs. Recruiter dashboard updates shortly after.
        evaluation_executor.submit(evaluate_response_background, response.id)
        return response

    def evaluate_response(self, response: InterviewResponse) -> EvaluationResult:
        existing = self.db.query(EvaluationResult).filter(EvaluationResult.response_id == response.id).first()
        if existing:
            return existing
        question = self.db.query(InterviewQuestion).filter(InterviewQuestion.id == response.question_id).first()
        context = question.context if question and question.context else {}
        text = self.text_analysis.analyze(
            question.question_text if question else "",
            response.transcript,
            ideal_answer=context.get("ideal_answer"),
            duration_seconds=response.duration_seconds,
            expected_keywords=context.get("expected_keywords", []),
            question_type=context.get("question_type"),
        )
        audio = self.audio_analysis.analyze(response.audio_path, response.transcript, response.duration_seconds)
        video = self.video_analysis.analyze(response.video_path)
        fused = self.fusion.late_fusion(text, audio, video, {"audio_path": response.audio_path, "video_path": response.video_path})
        result = EvaluationResult(
            interview_id=response.interview_id,
            response_id=response.id,
            text_score=text.score,
            audio_score=audio.score,
            video_score=video.score,
            confidence_score=fused.confidence_score,
            speaking_skills=fused.speaking_skills,
            answer_quality=fused.answer_quality,
            overall_performance_score=fused.performance_score,
            classification=fused.classification,
            text_features=text.features | {"depth": text.depth, "clarity": text.clarity, "examples": text.examples, "relevance": text.relevance},
            audio_features=audio.features,
            video_features=video.features,
            model_features=fused.model_features,
        )
        self.db.add(result)
        interview = self.db.query(Interview).filter(Interview.id == response.interview_id).first()
        if interview:
            scores = [r.overall_performance_score for r in self.db.query(EvaluationResult).filter(EvaluationResult.interview_id == interview.id).all()] + [result.overall_performance_score]
            interview.current_score = round(sum(scores) / len(scores), 2)
        self.db.commit()
        self.db.refresh(result)
        return result

    def complete(self, interview: Interview) -> Interview:
        interview.status = InterviewStatus.COMPLETED.value
        interview.completed_at = datetime.now(timezone.utc)
        scores = [e.overall_performance_score for e in self.db.query(EvaluationResult).filter(EvaluationResult.interview_id == interview.id).all()]
        interview.final_score = round(sum(scores) / len(scores), 2) if scores else interview.current_score
        interview.classification = self.fusion.classify(interview.final_score or 0)
        self.db.commit()
        return interview