from dataclasses import dataclass, field


@dataclass
class BehaviorObservation:
    interview_id: int
    event_type: str
    category: str
    timestamp_seconds: float
    duration_seconds: float = 0.0
    measurement_value: float | None = None
    confidence_score: float = 0.0
    screenshot_path: str | None = None
    metadata: dict = field(default_factory=dict)


@dataclass
class ThresholdDecision:
    triggered: bool
    event_type: str
    category: str
    penalty_points: int
    severity: str
    explanation: str
    measurement_value: float | None = None
    duration_seconds: float = 0.0
    confidence_score: float = 0.0
    metadata: dict = field(default_factory=dict)
