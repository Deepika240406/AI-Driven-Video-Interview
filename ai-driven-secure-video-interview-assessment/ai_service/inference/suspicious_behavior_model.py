from pathlib import Path


class SuspiciousBehaviorPredictor:
    """Serialized model loader for the Student Suspicious Behaviour model."""
    def __init__(self, model_path: str | Path):
        import joblib
        bundle = joblib.load(model_path)
        self.model = bundle["model"]
        self.label_encoder = bundle.get("label_encoder")
        self.feature_mode = bundle.get("feature_mode", "visual")
        self.metrics = bundle.get("metrics", {})

    def predict(self, features: list[float]) -> dict:
        proba = None
        if hasattr(self.model, "predict_proba"):
            proba = self.model.predict_proba([features])[0]
        pred = self.model.predict([features])[0]
        label = self.label_encoder.inverse_transform([pred])[0] if self.label_encoder else str(pred)
        confidence = float(max(proba)) if proba is not None else 0.0
        return {"label": str(label), "confidence": confidence, "probabilities": proba.tolist() if proba is not None else None}
