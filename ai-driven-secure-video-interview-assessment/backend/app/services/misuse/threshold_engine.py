import json
from pathlib import Path
from sqlalchemy.orm import Session
from app.models.misuse import ThresholdConfiguration
from app.services.misuse.types import BehaviorObservation, ThresholdDecision

CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "misuse_thresholds.json"


class ThresholdEngine:
    name = "misuse_threshold_engine"
    version = "1.0.0"

    def __init__(self, db: Session | None = None):
        self.db = db
        self.defaults = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))

    def health(self) -> dict:
        return {
            "status": "ok",
            "configurable": True,
            "config_path": str(CONFIG_PATH),
        }

    def get_all(self) -> dict:
        config = dict(self.defaults)

        if self.db:
            rows = self.db.query(ThresholdConfiguration).filter(
                ThresholdConfiguration.is_active.is_(True)
            ).all()

            for row in rows:
                config[row.key] = row.config

        return config

    def upsert(
        self,
        key: str,
        category: str,
        config: dict,
        updated_by: int | None = None,
        description: str | None = None,
    ) -> ThresholdConfiguration:
        if not self.db:
            raise RuntimeError("Database session is required")

        row = self.db.query(ThresholdConfiguration).filter(
            ThresholdConfiguration.key == key
        ).first()

        if not row:
            row = ThresholdConfiguration(key=key, category=category)

        row.config = config
        row.updated_by = updated_by
        row.description = description
        row.is_active = True

        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)

        return row

    def evaluate(self, obs: BehaviorObservation) -> list[ThresholdDecision]:
        cfg = self.get_all()

        handler = getattr(self, f"_eval_{obs.event_type}", None)

        if handler:
            return handler(obs, cfg)

        return []

    def _decision(
        self,
        obs: BehaviorObservation,
        points: int,
        severity: str,
        explanation: str,
    ) -> ThresholdDecision:
        return ThresholdDecision(
            True,
            obs.event_type,
            obs.category,
            points,
            severity,
            explanation,
            obs.measurement_value,
            obs.duration_seconds,
            obs.confidence_score,
            obs.metadata,
        )

    def _eval_core_behavior_classifier(self, obs, cfg):
        c = cfg["core_behavior_classifier"]

        pred = obs.metadata.get("model_prediction", {})
        label = str(pred.get("label", "")).lower()
        confidence = float(pred.get("confidence", obs.confidence_score or 0.0))

        if label == "suspicious" and confidence >= c["suspicious_confidence_threshold"]:
            return [
                self._decision(
                    obs,
                    c["penalty"],
                    c["severity"],
                    f"Student Suspicious Behaviour model classified behavior as suspicious with {confidence * 100:.1f}% confidence",
                )
            ]

        return []

    def _eval_face_visibility(self, obs, cfg):
        c = cfg["face_visibility"]
        m = obs.metadata

        out = []

        no_face_seconds = float(m.get("no_face_duration_seconds", 0) or 0)
        poor_lighting_seconds = float(m.get("poor_lighting_duration_seconds", 0) or 0)

        if no_face_seconds > c["no_face_seconds"]["threshold"]:
            r = c["no_face_seconds"]

            out.append(
                self._decision(
                    obs,
                    r["penalty"],
                    r["severity"],
                    f"Candidate face was not clearly visible for {no_face_seconds:.1f} seconds",
                )
            )

        if poor_lighting_seconds > c["poor_lighting_seconds"]["threshold"]:
            r = c["poor_lighting_seconds"]

            out.append(
                self._decision(
                    obs,
                    r["penalty"],
                    r["severity"],
                    f"Poor lighting affected camera visibility for {poor_lighting_seconds:.1f} seconds",
                )
            )

        return out

    def _eval_browser_security(self, obs, cfg):
        c = cfg["browser_security"]

        violation = str(obs.metadata.get("violation", obs.event_type)).lower()

        if violation == "tab_switch":
            return [
                self._decision(
                    obs,
                    c["tab_switch_penalty"],
                    c["severity"],
                    "Candidate switched tabs or the interview page became hidden",
                )
            ]

        if violation == "window_blur":
            return [
                self._decision(
                    obs,
                    c["window_blur_penalty"],
                    "MEDIUM",
                    "Candidate moved focus away from the interview window",
                )
            ]

        if violation == "fullscreen_exit":
            return [
                self._decision(
                    obs,
                    c["fullscreen_exit_penalty"],
                    c["severity"],
                    "Candidate exited fullscreen mode during the interview",
                )
            ]

        if violation in {"copy", "paste", "context_menu", "restricted_shortcut"}:
            return [
                self._decision(
                    obs,
                    c["copy_paste_penalty"],
                    "MEDIUM",
                    f"Candidate attempted {violation.replace('_', ' ')} during the interview",
                )
            ]

        return []

    def _eval_eye_gaze(self, obs, cfg):
        c = cfg["eye_gaze"]
        m = obs.metadata

        out = []

        if m.get("consecutive_look_away_seconds", 0) > c["consecutive_look_away_seconds"]["threshold"]:
            r = c["consecutive_look_away_seconds"]

            out.append(
                self._decision(
                    obs,
                    r["penalty"],
                    r["severity"],
                    f"Candidate looked away for {m.get('consecutive_look_away_seconds'):.1f} consecutive seconds",
                )
            )

        if m.get("rolling_look_away_ratio", 0) > c["rolling_look_away_ratio"]["threshold"]:
            r = c["rolling_look_away_ratio"]

            out.append(
                self._decision(
                    obs,
                    r["penalty"],
                    r["severity"],
                    f"Candidate looked away for {m.get('rolling_look_away_ratio') * 100:.0f}% of a {c['rolling_window_seconds']:.0f}s rolling window",
                )
            )

        if m.get("total_look_away_ratio", 0) > c["total_look_away_ratio"]["threshold"]:
            r = c["total_look_away_ratio"]

            out.append(
                self._decision(
                    obs,
                    r["penalty"],
                    r["severity"],
                    f"High risk gaze pattern: candidate looked away for {m.get('total_look_away_ratio') * 100:.0f}% of interview duration",
                )
            )

        return out

    def _eval_blink_rate(self, obs, cfg):
        c = cfg["blink_rate"]

        bpm = obs.measurement_value or obs.metadata.get("blink_rate_bpm", 0)

        if bpm < c["low_warning_min_bpm"] or bpm > c["extreme_high_bpm"]:
            return [
                self._decision(
                    obs,
                    c["extreme_penalty"],
                    "MEDIUM",
                    f"Abnormal blink rate detected: {bpm:.1f} blinks/min",
                )
            ]

        if c["low_warning_min_bpm"] <= bpm < c["normal_min_bpm"]:
            return [
                self._decision(
                    obs,
                    c["mild_penalty"],
                    "LOW",
                    f"Low blink rate detected: {bpm:.1f} blinks/min",
                )
            ]

        return []

    def _eval_head_pose(self, obs, cfg):
        c = cfg["head_pose"]
        m = obs.metadata

        out = []

        if abs(m.get("yaw_degrees", 0)) > c["yaw_degrees"] and m.get("turn_count_per_minute", 0) > c["turn_count_per_minute"]:
            out.append(
                self._decision(
                    obs,
                    c["turn_penalty"],
                    "MEDIUM",
                    f"Head turned away {m.get('turn_count_per_minute')} times within one minute",
                )
            )

        if m.get("sideways_duration_seconds", 0) > c["sideways_duration_seconds"]:
            out.append(
                self._decision(
                    obs,
                    c["sideways_penalty"],
                    "HIGH",
                    f"Candidate continuously faced sideways for {m.get('sideways_duration_seconds'):.1f} seconds",
                )
            )

        return out

    def _eval_head_rigidity(self, obs, cfg):
        c = cfg["head_rigidity"]

        d = obs.duration_seconds or obs.metadata.get("rigid_duration_seconds", 0)

        if d > c["high_duration_seconds"]:
            return [
                self._decision(
                    obs,
                    c["high_penalty"],
                    "MEDIUM",
                    f"Almost no head movement for {d:.1f} seconds",
                )
            ]

        if d > c["mild_duration_seconds"]:
            return [
                self._decision(
                    obs,
                    c["mild_penalty"],
                    "LOW",
                    f"Low head movement for {d:.1f} seconds",
                )
            ]

        return []

    def _eval_mobile_phone(self, obs, cfg):
        c = cfg["mobile_phone"]

        m = obs.metadata
        d = obs.duration_seconds
        count = m.get("repeated_count", 1)

        if obs.confidence_score < c["min_confidence"]:
            return []

        if d > c["visible_duration_seconds"]:
            penalty = c["repeated_penalty"] if count >= c["repeated_count"] else c["first_penalty"]
            sev = "CRITICAL" if penalty >= 8 else "HIGH"

            return [
                self._decision(
                    obs,
                    penalty,
                    sev,
                    f"Mobile phone detected for {d:.1f} seconds",
                )
            ]

        return []

    def _eval_additional_person(self, obs, cfg):
        c = cfg["additional_person"]

        people = int(obs.measurement_value or obs.metadata.get("person_count", 0))

        if obs.confidence_score >= c["min_confidence"] and people > c["max_people"]:
            return [
                self._decision(
                    obs,
                    c["penalty"],
                    "HIGH",
                    f"Additional person detected in frame: {people} people visible",
                )
            ]

        return []

    def _eval_long_pause(self, obs, cfg):
        c = cfg["long_pause"]
        d = obs.duration_seconds

        if d > c["high_seconds"]:
            return [
                self._decision(
                    obs,
                    c["high_penalty"],
                    "MEDIUM",
                    f"Response pause exceeded {d:.1f} seconds",
                )
            ]

        if d > c["mild_seconds"]:
            return [
                self._decision(
                    obs,
                    c["mild_penalty"],
                    "LOW",
                    f"Response pause exceeded {d:.1f} seconds",
                )
            ]

        return []

    def _eval_background_noise(self, obs, cfg):
        c = cfg["background_noise"]

        db = obs.measurement_value or obs.metadata.get("noise_db", 0)

        if db > c["high_db"]:
            return [
                self._decision(
                    obs,
                    c["high_penalty"],
                    "MEDIUM",
                    f"Background noise reached {db:.1f} dB",
                )
            ]

        if db > c["mild_db"]:
            return [
                self._decision(
                    obs,
                    c["mild_penalty"],
                    "LOW",
                    f"Background noise reached {db:.1f} dB",
                )
            ]

        return []

    def _eval_speech_consistency(self, obs, cfg):
        c = cfg["speech_consistency"]

        score = obs.measurement_value or obs.metadata.get("inconsistency_score", 0)
        count = obs.metadata.get("repeated_count", 1)

        if score > c["inconsistency_threshold"]:
            penalty = c["repeated_penalty"] if count >= c["repeated_count"] else c["first_penalty"]

            return [
                self._decision(
                    obs,
                    penalty,
                    "HIGH",
                    f"Speech style inconsistency detected with score {score:.2f}",
                )
            ]

        return []

    def _eval_response_delay(self, obs, cfg):
        c = cfg["response_delay"]
        d = obs.duration_seconds

        if d > c["high_seconds"]:
            return [
                self._decision(
                    obs,
                    c["high_penalty"],
                    "MEDIUM",
                    f"Candidate response delay was {d:.1f} seconds",
                )
            ]

        if d > c["mild_seconds"]:
            return [
                self._decision(
                    obs,
                    c["mild_penalty"],
                    "LOW",
                    f"Candidate response delay was {d:.1f} seconds",
                )
            ]

        return []

    def _eval_gaze_fixation(self, obs, cfg):
        c = cfg["gaze_fixation"]

        d = obs.duration_seconds

        if d > c["fixed_external_duration_seconds"]:
            return [
                self._decision(
                    obs,
                    c["penalty"],
                    "MEDIUM",
                    f"Gaze fixed toward the same external direction for {d:.1f} seconds",
                )
            ]

        return []

    def _eval_lip_sync(self, obs, cfg):
        c = cfg["lip_sync"]

        offset = abs(obs.measurement_value or obs.metadata.get("offset_seconds", 0))

        if offset > c["high_offset_seconds"]:
            return [
                self._decision(
                    obs,
                    c["high_penalty"],
                    "HIGH",
                    f"Lip-sync offset exceeded {offset * 1000:.0f} ms",
                )
            ]

        if offset > c["mild_offset_seconds"]:
            return [
                self._decision(
                    obs,
                    c["mild_penalty"],
                    "MEDIUM",
                    f"Lip-sync offset exceeded {offset * 1000:.0f} ms",
                )
            ]

        return []