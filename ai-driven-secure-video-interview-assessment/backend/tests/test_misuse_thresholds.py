from app.services.misuse.threshold_engine import ThresholdEngine
from app.services.misuse.types import BehaviorObservation


def test_eye_gaze_thresholds_trigger_penalty():
    obs = BehaviorObservation(
        interview_id=1,
        event_type="eye_gaze",
        category="visual",
        timestamp_seconds=12.0,
        duration_seconds=4.0,
        confidence_score=0.9,
        metadata={"consecutive_look_away_seconds": 4.0, "rolling_look_away_ratio": 0.7},
    )
    decisions = ThresholdEngine().evaluate(obs)
    assert sum(d.penalty_points for d in decisions) == 3


def test_bti_classification_boundaries():
    from app.services.misuse.bti_engine import BTIEngine
    engine = BTIEngine(db=None)  # type: ignore[arg-type]
    assert engine.classify(95) == "Excellent"
    assert engine.classify(80) == "Good"
    assert engine.classify(65) == "Moderate Risk"
    assert engine.classify(50) == "High Risk"
