from sqlalchemy.orm import Session
from app.models.interview import Interview
from app.models.misuse import BehavioralTrustworthinessIndex, MisuseEvent


class BTIEngine:
    name = "behavioral_trustworthiness_index"
    version = "2.0.0"

    SEVERITY_WEIGHTS = {
        "LOW": 1,
        "MEDIUM": 3,
        "HIGH": 8,
        "CRITICAL": 15,
    }

    CATEGORY_CAPS = {
        "mobile_phone": 70,
        "additional_person": 65,
        "browser_security": 75,
        "core_behavior_classifier": 70,
        "lip_sync": 75,
        "eye_gaze": 85,
        "face_visibility": 85,
        "background_noise": 90,
        "long_pause": 90,
        "speech_consistency": 75,
    }

    def __init__(self, db: Session):
        self.db = db

    def compute(self, interview_id: int) -> BehavioralTrustworthinessIndex:
        events = self.db.query(MisuseEvent).filter(
            MisuseEvent.interview_id == interview_id
        ).all()

        weighted_penalty = self._weighted_penalty(events)
        cap = self._category_cap(events)

        raw_bti = max(0.0, 100.0 - weighted_penalty)
        bti = min(raw_bti, cap)

        interview = self.db.query(Interview).filter(
            Interview.id == interview_id
        ).first()

        performance = float(
            (interview.final_score or interview.current_score or 0.0)
            if interview else 0.0
        )

        # Final score should use actual event penalty points,
        # not weighted BTI penalty, so recruiter sees a fair separation.
        total_penalty_score = int(sum(max(0, e.penalty_points or 0) for e in events))

        final_score = max(0.0, performance - total_penalty_score)

        summary = self._summary_from_events(
            events=events,
            weighted_penalty=weighted_penalty,
            cap=cap,
        )

        row = self.db.query(BehavioralTrustworthinessIndex).filter(
            BehavioralTrustworthinessIndex.interview_id == interview_id
        ).first()

        if not row:
            row = BehavioralTrustworthinessIndex(interview_id=interview_id)

        row.performance_score = round(performance, 2)
        row.total_penalty_score = total_penalty_score
        row.bti_score = round(bti, 2)
        row.integrity_level = self.classify(bti)
        row.final_interview_score = round(final_score, 2)
        row.event_count = len(events)
        row.summary = summary

        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)

        return row

    def _weighted_penalty(self, events: list[MisuseEvent]) -> float:
        total = 0.0

        for event in events:
            severity = str(event.severity or "LOW").upper()
            severity_weight = self.SEVERITY_WEIGHTS.get(severity, 1)

            event_points = float(event.penalty_points or 0)

            # Use both assigned penalty and severity weight.
            total += max(event_points, severity_weight)

        # Extra multiplier if many events happen.
        high_risk_count = len([
            e for e in events
            if str(e.severity or "").upper() in {"HIGH", "CRITICAL"}
        ])

        if high_risk_count >= 2:
            total += 10

        if len(events) >= 5:
            total += 5

        return round(total, 2)

    def _category_cap(self, events: list[MisuseEvent]) -> float:
        cap = 100.0

        event_types = {e.event_type for e in events}

        for event_type in event_types:
            if event_type in self.CATEGORY_CAPS:
                cap = min(cap, self.CATEGORY_CAPS[event_type])

        high_risk_events = [
            e for e in events
            if str(e.severity or "").upper() in {"HIGH", "CRITICAL"}
        ]

        if len(high_risk_events) >= 2:
            cap = min(cap, 50)

        return cap

    def classify(self, bti: float) -> str:
        if bti >= 90:
            return "Excellent"
        if bti >= 75:
            return "Good"
        if bti >= 60:
            return "Moderate Risk"
        return "High Risk"

    def _summary_from_events(
        self,
        events: list[MisuseEvent],
        weighted_penalty: float,
        cap: float,
    ) -> dict:
        by_type: dict[str, int] = {}
        by_severity: dict[str, int] = {}
        event_counts: dict[str, int] = {}

        for event in events:
            by_type[event.event_type] = (
                by_type.get(event.event_type, 0)
                + int(event.penalty_points or 0)
            )

            by_severity[event.severity] = (
                by_severity.get(event.severity, 0) + 1
            )

            event_counts[event.event_type] = (
                event_counts.get(event.event_type, 0) + 1
            )

        return {
            "penalty_by_type": by_type,
            "events_by_severity": by_severity,
            "event_counts": event_counts,
            "weighted_penalty": weighted_penalty,
            "bti_cap_applied": cap,
            "bti_formula": "BTI = min(100 - weighted_penalty, category_risk_cap)",
        }