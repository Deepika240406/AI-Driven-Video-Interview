from dataclasses import dataclass
from app.core.config import get_settings


@dataclass
class FusionResult:
    performance_score: float
    classification: str
    confidence_score: float
    speaking_skills: float
    answer_quality: float
    model_features: dict


class MultimodalInferenceService:
    name = "multimodal_recruitview_inference"
    version = "1.0.0"

    def __init__(self):
        self.model = None
        self.loaded_path = None

    def health(self) -> dict:
        return {"status": "ok", "model_path": get_settings().multimodal_model_path, "loaded": self.model is not None}

    def late_fusion(self, text_result, audio_result, video_result, media: dict | None = None) -> FusionResult:
        rule_score = round(text_result.score * 0.50 + audio_result.score * 0.20 + video_result.score * 0.30, 2)
        model_output = self._model_predict(media or {})
        if model_output:
            performance = round(rule_score * 0.65 + model_output["overall_score"] * 0.35, 2)
            model_features = model_output
        else:
            performance = rule_score
            model_features = {"mode": "rule_based_late_fusion", "recruitview_model_loaded": False}
        return FusionResult(
            performance_score=performance,
            classification=self.classify(performance),
            confidence_score=round((audio_result.confidence * 0.55) + (video_result.eye_contact * 0.45), 2),
            speaking_skills=round((audio_result.score * 0.70) + (text_result.clarity * 0.30), 2),
            answer_quality=round((text_result.score * 0.80) + (audio_result.score * 0.10) + (video_result.score * 0.10), 2),
            model_features=model_features,
        )

    def classify(self, score: float) -> str:
        if score >= 80:
            return "Excellent"
        if score >= 50:
            return "Good"
        return "Needs Improvement"

    def _model_predict(self, media: dict) -> dict | None:
        # Hook for ai_service.inference.model.RecruitViewMultimodalPredictor.
        return None
