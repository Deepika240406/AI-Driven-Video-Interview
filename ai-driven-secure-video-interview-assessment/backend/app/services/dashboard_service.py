from sqlalchemy.orm import Session
from app.models.interview import Interview, InterviewQuestion, InterviewResponse
from app.models.evaluation import EvaluationResult
from app.models.candidate_profile import CandidateProfile
from app.models.job import JobMatch, JobPosting
from app.services.job_matching import JobMatchingService


class DashboardService:
    def __init__(self, db: Session):
        self.db = db

    def recruiter_interview(self, interview_id: int) -> dict:
        interview = self.db.query(Interview).filter(Interview.id == interview_id).first()
        if not interview:
            return {}
        profile = self.db.query(CandidateProfile).filter(CandidateProfile.user_id == interview.candidate_id).first()
        job = self.db.query(JobPosting).filter(JobPosting.id == interview.job_id).first()
        match = self.db.query(JobMatch).filter(JobMatch.job_id == interview.job_id, JobMatch.candidate_id == interview.candidate_id).order_by(JobMatch.id.desc()).first()
        # If the recruiter did not manually call /jobs/{job_id}/match/{candidate_id},
        # compute the match automatically for dashboard display as soon as both
        # the job description and parsed candidate profile exist.
        if not match and profile and job and profile.resume_text:
            result = JobMatchingService().match(profile, job)
            match = JobMatch(job_id=job.id, candidate_id=interview.candidate_id, **result.__dict__)
            self.db.add(match)
            self.db.commit()
            self.db.refresh(match)
        rows = []
        for question in interview.questions:
            response = self.db.query(InterviewResponse).filter(InterviewResponse.question_id == question.id).first()
            eval_result = self.db.query(EvaluationResult).filter(EvaluationResult.response_id == response.id).first() if response else None
            rows.append({
                "question_id": question.id,
                "sequence_number": question.sequence_number,
                "question": question.question_text,
                "difficulty": question.difficulty,
                "answer": response.transcript if response else None,
                "scores": None if not eval_result else {
                    "text": eval_result.text_score,
                    "audio": eval_result.audio_score,
                    "video": eval_result.video_score,
                    "confidence": eval_result.confidence_score,
                    "speaking_skills": eval_result.speaking_skills,
                    "answer_quality": eval_result.answer_quality,
                    "overall": eval_result.overall_performance_score,
                    "classification": eval_result.classification,
                },
                "features": None if not eval_result else {
                    "text": eval_result.text_features,
                    "audio": eval_result.audio_features,
                    "video": eval_result.video_features,
                },
            })
        return {
            "interview": {"id": interview.id, "status": interview.status, "current_score": interview.current_score, "final_score": interview.final_score, "classification": interview.classification},
            "candidate_profile": None if not profile else {
                "name": profile.parsed_name,
                "email": profile.email,
                "phone": profile.phone,
                "summary": profile.summary,
                "skills": profile.technical_skills,
                "languages": profile.programming_languages,
                "education": profile.education,
                "projects": profile.projects,
            },
            "job": None if not job else {"title": job.title, "description": job.description, "required_skills": job.required_skills},
            "job_match": None if not match else {"overall_match": match.overall_match, "skill_match": match.skill_match, "experience_match": match.experience_match, "education_match": match.education_match, "certification_match": match.certification_match},
            "question_analysis": rows,
            "charts": {
                "confidence_trend": [{"q": r["sequence_number"], "value": (r["scores"] or {}).get("confidence", 0)} for r in rows],
                "performance_trend": [{"q": r["sequence_number"], "value": (r["scores"] or {}).get("overall", 0)} for r in rows],
                "modality_radar": self._radar(rows),
            },
        }

    def _radar(self, rows: list[dict]) -> list[dict]:
        keys = ["text", "audio", "video", "confidence", "speaking_skills", "answer_quality"]
        out = []
        for key in keys:
            vals = [(r["scores"] or {}).get(key, 0) for r in rows if r.get("scores")]
            out.append({"metric": key.replace("_", " ").title(), "value": round(sum(vals) / len(vals), 2) if vals else 0})
        return out
