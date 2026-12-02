from sqlalchemy.orm import Session

from app.models.evaluation import EvaluationResult
from app.models.misuse import BehaviorTimeline, BehavioralTrustworthinessIndex, MisuseEvent
from app.services.misuse.bti_engine import BTIEngine


class IntegrityDashboardService:
    def __init__(self, db: Session):
        self.db = db

    def dashboard(self, interview_id: int) -> dict:
        # Always recompute so performance, total penalty, BTI and final score are fresh.
        bti = BTIEngine(self.db).compute(interview_id)

        events = self.db.query(MisuseEvent).filter(
            MisuseEvent.interview_id == interview_id
        ).order_by(MisuseEvent.timestamp_seconds).all()

        timeline = self.db.query(BehaviorTimeline).filter(
            BehaviorTimeline.interview_id == interview_id
        ).order_by(BehaviorTimeline.timestamp_seconds).all()

        distribution: dict[str, int] = {}

        for event in events:
            distribution[event.event_type] = (
                distribution.get(event.event_type, 0)
                + int(event.penalty_points or 0)
            )

        phone_chart = self._phone_chart(timeline, events)
        eye_chart = self._metric(timeline, "eye_gaze", "rolling_look_away_ratio")
        head_chart = self._metric(timeline, "head_pose", "yaw_degrees")
        lip_chart = self._metric(timeline, "lip_sync_status", "offset_seconds")

        answer_quality_score = self._answer_quality(interview_id)
        recommendation = self._recommendation(
            bti=bti,
            events=events,
            answer_quality_score=answer_quality_score,
        )

        return {
            "bti": {
                "performance_score": bti.performance_score,
                "total_penalty_score": bti.total_penalty_score,
                "bti_score": bti.bti_score,
                "integrity_level": bti.integrity_level,
                "final_interview_score": bti.final_interview_score,
            },
            "answer_quality_score": answer_quality_score,
            "recommendation": recommendation,
            "penalty_summary": distribution,
            "misuse_category_distribution": [
                {"name": k, "value": v}
                for k, v in distribution.items()
            ],
            "events": [self._event(e) for e in events],
            "behavior_timeline": [
                {
                    "time": round(t.timestamp_seconds, 1),
                    "metric": t.metric_name,
                    "value": t.value,
                }
                for t in timeline
            ],
            "charts": {
                "eye_contact": eye_chart,
                "blink_rate": self._metric(timeline, "blink_rate", "blink_rate_bpm"),
                "head_pose": head_chart,
                "response_delay": self._duration(timeline, "response_delay"),
                "background_noise": self._metric(timeline, "background_noise", "noise_db"),
                "lip_sync": lip_chart,
                "face_visibility": self._metric(timeline, "face_visibility", "brightness"),
                "phone_detection": phone_chart,
                "browser_security": self._duration(timeline, "browser_security"),
            },
            "chart_status": {
                "phone_detection_points": len(phone_chart),
                "eye_contact_points": len(eye_chart),
                "head_pose_points": len(head_chart),
                "lip_sync_points": len(lip_chart),
            },
        }

    def _event(self, e: MisuseEvent) -> dict:
        return {
            "id": e.id,
            "time": round(e.timestamp_seconds, 1),
            "seek": round(e.video_seek_seconds, 1),
            "type": e.event_type,
            "category": e.category,
            "duration": round(e.duration_seconds, 2),
            "confidence": e.confidence_score,
            "severity": e.severity,
            "penalty": e.penalty_points,
            "explanation": e.explanation,
            "screenshot": e.screenshot_path,
            "metadata": e.event_metadata,
        }

    def _metric(self, timeline, metric, key):
        rows = []

        for t in timeline:
            if t.metric_name != metric:
                continue

            value = t.value.get(key)

            if value is None:
                value = t.value.get("measurement_value", 0)

            rows.append({
                "time": round(t.timestamp_seconds, 1),
                "value": round(float(value or 0), 3),
            })

        return self._dedupe_points(rows)

    def _duration(self, timeline, metric):
        rows = []

        for t in timeline:
            if t.metric_name != metric:
                continue

            rows.append({
                "time": round(t.timestamp_seconds, 1),
                "value": round(float(t.value.get("duration_seconds", 0) or 0), 3),
            })

        return self._dedupe_points(rows)

    def _phone_chart(self, timeline, events):
        rows = self._duration(timeline, "phone_status")

        for t in timeline:
            if t.metric_name == "mobile_phone":
                rows.append({
                    "time": round(t.timestamp_seconds, 1),
                    "value": round(float(t.value.get("duration_seconds", 0) or 0), 3),
                })

        for e in events:
            if e.event_type == "mobile_phone":
                rows.append({
                    "time": round(e.timestamp_seconds, 1),
                    "value": round(float(e.duration_seconds or 0), 3),
                })

        return self._dedupe_points(sorted(rows, key=lambda x: x["time"]))

    def _dedupe_points(self, rows):
        out = []
        seen = set()

        for row in rows:
            key = (row["time"], row["value"])

            if key not in seen:
                out.append(row)
                seen.add(key)

        return out

    def _answer_quality(self, interview_id: int) -> float:
        rows = self.db.query(EvaluationResult).filter(
            EvaluationResult.interview_id == interview_id
        ).all()

        if not rows:
            return 0.0

        values = [
            float(r.answer_quality or r.text_score or r.overall_performance_score or 0)
            for r in rows
        ]

        return round(sum(values) / len(values), 2)

    def _recommendation(
        self,
        bti: BehavioralTrustworthinessIndex,
        events: list[MisuseEvent],
        answer_quality_score: float,
    ) -> dict:
        performance = float(bti.performance_score or 0)
        integrity = float(bti.bti_score or 0)
        final = float(bti.final_interview_score or 0)
        total_penalty = int(bti.total_penalty_score or 0)

        has_integrity_events = len(events) > 0

        high_events = [
            e for e in events
            if e.severity in {"HIGH", "CRITICAL"}
        ]

        phone_events = [
            e for e in events
            if e.event_type == "mobile_phone"
        ]

        browser_events = [
            e for e in events
            if e.event_type == "browser_security"
        ]

        person_events = [
            e for e in events
            if e.event_type == "additional_person"
        ]

        answer_good = answer_quality_score >= 75 and performance >= 70
        answer_poor = answer_quality_score < 60 or performance < 60
        high_integrity_risk = (
            integrity < 75
            or total_penalty >= 15
            or len(high_events) >= 2
            or bool(phone_events)
            or bool(person_events)
        )

        strengths: list[str] = []
        risks: list[str] = []

        # Answer quality explanation
        if answer_quality_score >= 80:
            strengths.append(
                "Candidate gave strong answers with good relevance, depth, structure, and technical explanation."
            )
        elif answer_quality_score >= 70:
            strengths.append(
                "Candidate answers are acceptable, but recruiter should verify technical correctness manually."
            )
        elif answer_quality_score >= 60:
            risks.append(
                "Candidate answers are borderline; answer quality is not strong enough for direct selection."
            )
        else:
            risks.append(
                "Candidate answer quality is poor; responses lack sufficient relevance, depth, or correctness."
            )

        # Integrity explanation
        if not has_integrity_events:
            strengths.append(
                "No integrity violations were recorded during the interview."
            )
        else:
            risks.append(
                "Integrity event(s) were recorded. Candidate should not be directly recommended without human review."
            )
            risks.append(
                f"Total penalty score is {total_penalty}; BTI is {integrity:.1f}."
            )

        if phone_events:
            risks.append(
                "Mobile phone was detected during the interview. This is a serious integrity concern."
            )

        if browser_events:
            risks.append(
                "Browser/security violation was detected, such as tab switching, fullscreen exit, restricted shortcut, or external navigation."
            )

        if person_events:
            risks.append(
                "Additional person was detected. Recruiter must verify whether this was a false positive before making a decision."
            )

        if high_events:
            risks.append(
                f"{len(high_events)} high/critical integrity event(s) require manual evidence review."
            )

        # STRICT DECISION LOGIC
        if high_integrity_risk:
            decision = "Not Recommended"
            reason = (
                "Candidate has significant integrity risk. Even if some answers are acceptable, "
                "the interview cannot be directly trusted without strong manual evidence review."
            )

        elif has_integrity_events and answer_poor:
            decision = "Strictly Not Recommended"
            reason = (
                "Candidate has both integrity issue(s) and poor answer quality. "
                "This combination does not meet the selection threshold."
            )

        elif has_integrity_events and answer_good:
            decision = "Needs Human Video / Evidence Review"
            reason = (
                "Candidate answers appear valid, but integrity event(s) were detected. "
                "Recruiter must manually review screenshots, timestamps, and interview evidence before deciding."
            )

        elif not has_integrity_events and answer_good and final >= 75:
            decision = "Recommended"
            reason = (
                "Candidate has good answer quality, acceptable performance score, and no recorded integrity violations."
            )

        elif not has_integrity_events and not answer_good:
            decision = "Not Recommended / Technical Review Needed"
            reason = (
                "No integrity issue was detected, but answer quality or performance score is not strong enough for direct selection."
            )

        else:
            decision = "Needs Manual Review"
            reason = (
                "The automated system cannot confidently recommend or reject. Recruiter should review answer quality and evidence."
            )

        return {
            "decision": decision,
            "reason": reason,
            "strengths": strengths,
            "risks": risks,
            "answer_quality_score": answer_quality_score,
            "score_formula": (
                "Performance Score is separate. "
                "BTI = max(0, 100 - Total Penalty Score). "
                "Final Interview Score = max(0, Performance Score - Total Penalty Score)."
            ),
            "fairness_note": (
                "Do not reject solely from automated flags. Use screenshots, timestamps, "
                "answer quality, and recruiter judgment for the final hiring decision."
            ),
        }