import statistics
from sqlalchemy.orm import Session
from app.models.misuse import BehaviorTimeline
from app.services.job_matching import JobMatchingService
from app.services.misuse.behavior_analysis_service import BehaviorAnalysisService
from app.services.misuse.types import BehaviorObservation


class SpeechConsistencyService:
    """Whisper transcript + Sentence-Transformers semantic/style consistency detector."""
    def __init__(self, db: Session):
        self.db = db
        self.matcher = JobMatchingService()

    def analyze_transcript(self, interview_id: int, transcript: str, timestamp_seconds: float, question_id: int | None = None):
        previous = self.db.query(BehaviorTimeline).filter(BehaviorTimeline.interview_id == interview_id, BehaviorTimeline.metric_name == "answer_style").all()
        words = transcript.split()
        avg_len = statistics.mean([len(w) for w in words]) if words else 0
        unique_ratio = len(set(w.lower() for w in words)) / max(1, len(words))
        style = {"avg_word_length": avg_len, "unique_ratio": unique_ratio, "word_count": len(words), "question_id": question_id}
        if not previous:
            obs = BehaviorObservation(interview_id, "answer_style", "text", timestamp_seconds, confidence_score=1.0, metadata=style)
            BehaviorAnalysisService(self.db)._record_timeline(obs)
            return []
        prev_vals = [p.value for p in previous[-5:]]
        prev_avg = statistics.mean([v.get("avg_word_length", avg_len) for v in prev_vals])
        prev_unique = statistics.mean([v.get("unique_ratio", unique_ratio) for v in prev_vals])
        lexical_shift = min(1.0, abs(avg_len - prev_avg) / max(prev_avg, 1.0) + abs(unique_ratio - prev_unique))
        # If the answer is semantically unrelated to earlier style/context while lexical quality jumps, flag it.
        semantic_refs = " ".join([str(v.get("sample", "")) for v in prev_vals])
        semantic = self.matcher.semantic_similarity(transcript, semantic_refs) / 100 if semantic_refs.strip() else 0.5
        inconsistency = min(1.0, lexical_shift * 0.65 + (1.0 - semantic) * 0.35)
        repeated = len([p for p in previous if p.value.get("inconsistency_score", 0) > 0.70]) + 1
        style["sample"] = transcript[:300]
        style["inconsistency_score"] = inconsistency
        style["repeated_count"] = repeated
        analyzer = BehaviorAnalysisService(self.db)
        analyzer._record_timeline(BehaviorObservation(interview_id, "answer_style", "text", timestamp_seconds, confidence_score=1.0, metadata=style))
        obs = BehaviorObservation(interview_id, "speech_consistency", "text", timestamp_seconds, measurement_value=inconsistency, confidence_score=0.80, metadata=style)
        return analyzer.process_observation(obs)
