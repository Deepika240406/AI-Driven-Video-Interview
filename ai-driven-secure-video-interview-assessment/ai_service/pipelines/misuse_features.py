from pathlib import Path
from app.core.config import get_settings


STUDENT_COLUMNS = [
    "face_present", "no_of_face", "face_x", "face_y", "face_w", "face_h",
    "left_eye_x", "left_eye_y", "right_eye_x", "right_eye_y", "nose_tip_x", "nose_tip_y",
    "mouth_x", "mouth_y", "face_conf", "hand_count", "left_hand_x", "left_hand_y",
    "right_hand_x", "right_hand_y", "hand_obj_interaction", "head_pose", "head_pitch",
    "head_yaw", "head_roll", "phone_present", "phone_loc_x", "phone_loc_y",
    "phone_conf", "gaze_on_script", "gaze_direction", "gazePoint_x", "gazePoint_y",
    "pupil_left_x", "pupil_left_y", "pupil_right_x", "pupil_right_y",
]

# Columns that must be present before we trust the trained Student Suspicious Behaviour CSV model.
# Live webcam telemetry does NOT contain full landmark schema, so using the model with many
# default zeros causes false 100% suspicious predictions. Therefore the model is only used
# when the frontend/backend sends explicit full student-dataset features.
REQUIRED_FULL_SCHEMA_COLUMNS = {
    "face_x", "face_y", "face_w", "face_h",
    "left_eye_x", "left_eye_y", "right_eye_x", "right_eye_y",
    "nose_tip_x", "nose_tip_y", "mouth_x", "mouth_y",
    "hand_count", "head_pose", "phone_present", "gaze_direction",
    "gazePoint_x", "gazePoint_y", "pupil_left_x", "pupil_left_y",
    "pupil_right_x", "pupil_right_y",
}


class CoreBehaviorClassifier:
    """Inference adapter for the model trained on the Student Suspicious Behaviour Dataset.

    Important: this model was trained on the uploaded CSV landmark schema. During live webcam
    interviews, many exact landmark columns may be unavailable. To avoid false penalties, the
    classifier only runs when either:
      1. `behavior_features` is supplied explicitly, or
      2. `student_dataset_schema=true` and enough required CSV columns are present.

    Real-time proctoring events such as phone, gaze, face visibility, and tab switch are handled
    by separate deterministic detectors and threshold rules.
    """
    name = "student_suspicious_behavior_classifier"
    version = "1.1.0"

    def __init__(self, model_path: str | None = None):
        self.model_path = model_path or get_settings().misuse_behavior_model_path
        self._predictor = None

    def health(self) -> dict:
        return {"status": "ok", "model_path": self.model_path, "loaded": self._predictor is not None}

    def is_applicable(self, metrics: dict) -> bool:
        if "behavior_features" in metrics:
            return True
        if not metrics.get("student_dataset_schema"):
            return False
        present = {col for col in REQUIRED_FULL_SCHEMA_COLUMNS if col in metrics}
        return len(present) >= int(len(REQUIRED_FULL_SCHEMA_COLUMNS) * 0.85)

    def predict(self, metrics: dict) -> dict | None:
        if not self.is_applicable(metrics):
            return None
        predictor = self._load()
        if predictor is None:
            return None
        if "behavior_features" in metrics:
            features = [float(x) for x in metrics["behavior_features"]]
        else:
            features = self._extract_features(metrics)
        return predictor.predict(features)

    def _load(self):
        if self._predictor is not None:
            return self._predictor
        if not self.model_path:
            return None
        path = Path(self.model_path)
        if not path.is_absolute():
            candidates = [Path.cwd() / path, Path.cwd().parent / path, Path("/app") / path]
            path = next((p for p in candidates if p.exists()), path)
        if not path.exists():
            return None
        try:
            from ai_service.inference.suspicious_behavior_model import SuspiciousBehaviorPredictor
        except Exception:
            import sys
            project_root = Path(__file__).resolve().parents[4]
            if str(project_root) not in sys.path:
                sys.path.append(str(project_root))
            from ai_service.inference.suspicious_behavior_model import SuspiciousBehaviorPredictor
        self._predictor = SuspiciousBehaviorPredictor(path)
        return self._predictor

    def _extract_features(self, metrics: dict) -> list[float]:
        try:
            from ai_service.pipelines.misuse_features import extract_student_suspicious_csv_features
        except Exception:
            import sys
            project_root = Path(__file__).resolve().parents[4]
            if str(project_root) not in sys.path:
                sys.path.append(str(project_root))
            from ai_service.pipelines.misuse_features import extract_student_suspicious_csv_features
        return extract_student_suspicious_csv_features(metrics)