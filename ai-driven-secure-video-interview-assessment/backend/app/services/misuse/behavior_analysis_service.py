from pathlib import Path
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.models.misuse import BehaviorTimeline, CapturedScreenshot, MisuseEvent
from app.services.misuse.bti_engine import BTIEngine
from app.services.misuse.core_behavior_classifier import CoreBehaviorClassifier
from app.services.misuse.detectors import (
    AudioMisuseDetector,
    BlinkRateDetector,
    EyeGazeDetector,
    FaceVisibilityDetector,
    HeadPoseDetector,
    LipSyncVerifier,
    ObjectDetector,
    file_sha256,
)
from app.services.misuse.penalty_engine import PenaltyEngine
from app.services.misuse.threshold_engine import ThresholdEngine
from app.services.misuse.types import BehaviorObservation


class BehaviorAnalysisService:
    name = "real_time_misuse_assistance_detection"
    version = "1.0.0"

    def __init__(self, db: Session):
        self.db = db
        self.threshold_engine = ThresholdEngine(db)
        self.penalty_engine = PenaltyEngine(db)

        self.face = FaceVisibilityDetector()
        self.eye = EyeGazeDetector()
        self.blink = BlinkRateDetector()
        self.head = HeadPoseDetector()
        self.objects = ObjectDetector()
        self.audio = AudioMisuseDetector()
        self.lipsync = LipSyncVerifier()
        self.core_classifier = CoreBehaviorClassifier()

    def health(self) -> dict:
        return {
            "status": "ok",
            "async_safe": True,
            "phase1_pipeline_modified": False,
        }

    def process_observation(self, obs: BehaviorObservation) -> list[MisuseEvent]:
        self._record_timeline(obs)

        decisions = self.threshold_engine.evaluate(obs)

        events: list[MisuseEvent] = []

        for decision in decisions:
            if (
                decision.triggered
                and decision.penalty_points > 0
                and self._should_record_penalty(obs)
            ):
                events.append(self.penalty_engine.record(obs, decision))

        if events:
            BTIEngine(self.db).compute(obs.interview_id)

        return events

    def process_frame(
        self,
        interview_id: int,
        frame_path: str,
        timestamp_seconds: float,
        metrics: dict,
    ) -> list[MisuseEvent]:
        events: list[MisuseEvent] = []

        metrics = self.face.estimate(frame_path, metrics)

        core_prediction = self.core_classifier.predict(metrics)

        if core_prediction:
            metadata = metrics | {
                "model_prediction": core_prediction,
                "dataset": "Students suspicious behaviors detection dataset_V1.csv",
            }

            events += self.process_observation(
                BehaviorObservation(
                    interview_id,
                    "core_behavior_classifier",
                    "ml_behavior",
                    timestamp_seconds,
                    measurement_value=float(core_prediction.get("confidence", 0.0)),
                    confidence_score=float(core_prediction.get("confidence", 0.0)),
                    screenshot_path=frame_path,
                    metadata=metadata,
                )
            )

        if any(
            k in metrics
            for k in [
                "face_present",
                "no_of_face",
                "brightness",
                "no_face_duration_seconds",
                "poor_lighting_duration_seconds",
            ]
        ):
            events += self.process_observation(
                BehaviorObservation(
                    interview_id,
                    "face_visibility",
                    "camera_quality",
                    timestamp_seconds,
                    duration_seconds=max(
                        float(metrics.get("no_face_duration_seconds", 0.0) or 0.0),
                        float(metrics.get("poor_lighting_duration_seconds", 0.0) or 0.0),
                    ),
                    measurement_value=float(metrics.get("brightness", 0.0) or 0.0),
                    confidence_score=float(metrics.get("face_conf", 0.75) or 0.75),
                    screenshot_path=frame_path,
                    metadata=metrics,
                )
            )

        gaze = self.eye.estimate(frame_path, metrics)

        events += self.process_observation(
            BehaviorObservation(
                interview_id,
                "eye_gaze",
                "visual",
                timestamp_seconds,
                duration_seconds=float(gaze.get("consecutive_look_away_seconds", 0.0)),
                confidence_score=float(gaze.get("confidence", 0.8)),
                screenshot_path=frame_path,
                metadata=gaze,
            )
        )

        if float(metrics.get("fixed_external_duration_seconds", 0.0)) > 0:
            events += self.process_observation(
                BehaviorObservation(
                    interview_id,
                    "gaze_fixation",
                    "visual",
                    timestamp_seconds,
                    duration_seconds=float(metrics.get("fixed_external_duration_seconds", 0.0)),
                    confidence_score=float(metrics.get("confidence", 0.8)),
                    screenshot_path=frame_path,
                    metadata=metrics,
                )
            )

        blink = self.blink.estimate(metrics)

        if blink["blink_rate_bpm"]:
            events += self.process_observation(
                BehaviorObservation(
                    interview_id,
                    "blink_rate",
                    "visual",
                    timestamp_seconds,
                    measurement_value=blink["blink_rate_bpm"],
                    confidence_score=0.85,
                    screenshot_path=frame_path,
                    metadata=blink,
                )
            )

        head = self.head.estimate(metrics)

        events += self.process_observation(
            BehaviorObservation(
                interview_id,
                "head_pose",
                "visual",
                timestamp_seconds,
                duration_seconds=head.get("sideways_duration_seconds", 0),
                measurement_value=head.get("yaw_degrees"),
                confidence_score=0.85,
                screenshot_path=frame_path,
                metadata=head,
            )
        )

        if float(metrics.get("rigid_duration_seconds", 0.0)) > 0:
            events += self.process_observation(
                BehaviorObservation(
                    interview_id,
                    "head_rigidity",
                    "visual",
                    timestamp_seconds,
                    duration_seconds=float(metrics.get("rigid_duration_seconds", 0.0)),
                    confidence_score=0.75,
                    screenshot_path=frame_path,
                    metadata=metrics,
                )
            )

        obj = self.objects.detect(frame_path, metrics)

        # Always store phone status timeline so recruiter charts show live zero/non-zero values.
        self._record_timeline(
            BehaviorObservation(
                interview_id,
                "phone_status",
                "object",
                timestamp_seconds,
                duration_seconds=float(obj.get("phone_visible_duration_seconds", 0.0) or 0.0),
                measurement_value=1.0 if obj.get("phone_detected") else 0.0,
                confidence_score=float(obj.get("phone_confidence", 0.0) or 0.0),
                screenshot_path=frame_path,
                metadata=obj,
            )
        )

        # Store lip-sync timeline.
        lip_offset = float(metrics.get("lip_sync_offset_seconds", 0.0) or 0.0)
        lip_conf = float(metrics.get("lip_sync_confidence", 0.75) or 0.75)

        self._record_timeline(
            BehaviorObservation(
                interview_id,
                "lip_sync_status",
                "multimodal",
                timestamp_seconds,
                measurement_value=lip_offset,
                confidence_score=lip_conf,
                screenshot_path=frame_path,
                metadata={"offset_seconds": lip_offset},
            )
        )

        if lip_offset > 0:
            events += self.process_observation(
                BehaviorObservation(
                    interview_id,
                    "lip_sync",
                    "multimodal",
                    timestamp_seconds,
                    measurement_value=lip_offset,
                    confidence_score=lip_conf,
                    screenshot_path=frame_path,
                    metadata={"offset_seconds": lip_offset},
                )
            )

        if obj.get("phone_detected") or obj.get("phone_visible_duration_seconds"):
            phone_duration, repeated_count = self._phone_state(
                interview_id,
                timestamp_seconds,
                float(obj.get("phone_visible_duration_seconds", metrics.get("visible_duration_seconds", 0))),
            )

            obj = obj | {
                "phone_visible_duration_seconds": phone_duration,
                "repeated_count": repeated_count,
            }

            events += self.process_observation(
                BehaviorObservation(
                    interview_id,
                    "mobile_phone",
                    "object",
                    timestamp_seconds,
                    duration_seconds=phone_duration,
                    confidence_score=float(
                        obj.get("phone_confidence", self._max_conf(obj.get("phone_boxes", [])))
                    ),
                    screenshot_path=frame_path,
                    metadata=obj,
                )
            )

        if int(obj.get("person_count", 0)) > 1:
            events += self.process_observation(
                BehaviorObservation(
                    interview_id,
                    "additional_person",
                    "object",
                    timestamp_seconds,
                    measurement_value=float(obj.get("person_count", 0)),
                    confidence_score=float(
                        obj.get("person_confidence", self._max_conf(obj.get("person_boxes", []), 0.8))
                    ),
                    screenshot_path=frame_path,
                    metadata=obj,
                )
            )

        self._record_screenshot(interview_id, frame_path, timestamp_seconds, obj)

        return events

    def process_audio(
        self,
        interview_id: int,
        audio_path: str | None,
        timestamp_seconds: float,
        metrics: dict,
    ) -> list[MisuseEvent]:
        metrics = self.audio.estimate_pause_and_noise(audio_path, metrics)

        events = []

        if float(metrics.get("pause_duration_seconds", 0.0)) > 0:
            events += self.process_observation(
                BehaviorObservation(
                    interview_id,
                    "long_pause",
                    "audio",
                    timestamp_seconds,
                    duration_seconds=float(metrics.get("pause_duration_seconds")),
                    confidence_score=0.8,
                    metadata=metrics,
                )
            )

        if float(metrics.get("noise_db", 0.0)) > 0:
            events += self.process_observation(
                BehaviorObservation(
                    interview_id,
                    "background_noise",
                    "audio",
                    timestamp_seconds,
                    measurement_value=float(metrics.get("noise_db")),
                    confidence_score=0.8,
                    metadata=metrics,
                )
            )

        return events

    def process_lip_sync(
        self,
        interview_id: int,
        timestamp_seconds: float,
        video_path: str | None,
        audio_path: str | None,
        metrics: dict,
    ) -> list[MisuseEvent]:
        sync = self.lipsync.verify(video_path, audio_path, metrics)

        return self.process_observation(
            BehaviorObservation(
                interview_id,
                "lip_sync",
                "multimodal",
                timestamp_seconds,
                measurement_value=sync["offset_seconds"],
                confidence_score=sync["sync_confidence"],
                metadata=sync,
            )
        )

    def process_response_delay(
        self,
        interview_id: int,
        timestamp_seconds: float,
        delay_seconds: float,
        question_id: int | None = None,
    ) -> list[MisuseEvent]:
        return self.process_observation(
            BehaviorObservation(
                interview_id,
                "response_delay",
                "interaction",
                timestamp_seconds,
                duration_seconds=delay_seconds,
                confidence_score=1.0,
                metadata={"question_id": question_id},
            )
        )

    def _record_timeline(self, obs: BehaviorObservation) -> None:
        self.db.add(
            BehaviorTimeline(
                interview_id=obs.interview_id,
                metric_name=obs.event_type,
                timestamp_seconds=obs.timestamp_seconds,
                value={
                    "duration_seconds": obs.duration_seconds,
                    "measurement_value": obs.measurement_value,
                    "confidence_score": obs.confidence_score,
                    **obs.metadata,
                },
            )
        )

        self.db.commit()

    def _should_record_penalty(self, obs: BehaviorObservation) -> bool:
        """Avoid duplicate penalties every frame."""

        one_time_events = {
            "mobile_phone",
            "additional_person",
            "core_behavior_classifier",
        }

        if obs.event_type in one_time_events:
            existing = self.db.query(MisuseEvent).filter(
                MisuseEvent.interview_id == obs.interview_id,
                MisuseEvent.event_type == obs.event_type,
            ).first()

            if existing:
                return False

        cooldowns = {
            "core_behavior_classifier": 99999.0,
            "mobile_phone": 99999.0,
            "additional_person": 99999.0,
            "eye_gaze": 10.0,
            "face_visibility": 15.0,
            "head_pose": 10.0,
            "head_rigidity": 20.0,
            "blink_rate": 60.0,
            "background_noise": 20.0,
            "long_pause": 20.0,
            "browser_security": 3.0,
            "gaze_fixation": 20.0,
            "lip_sync": 20.0,
        }

        cooldown = cooldowns.get(obs.event_type, 10.0)

        recent = self.db.query(MisuseEvent).filter(
            MisuseEvent.interview_id == obs.interview_id,
            MisuseEvent.event_type == obs.event_type,
            MisuseEvent.timestamp_seconds >= max(0.0, obs.timestamp_seconds - cooldown),
        ).first()

        return recent is None

    def _record_screenshot(
        self,
        interview_id: int,
        frame_path: str,
        timestamp_seconds: float,
        metadata: dict,
    ) -> None:
        if not frame_path:
            return

        self.db.add(
            CapturedScreenshot(
                interview_id=interview_id,
                file_path=frame_path,
                timestamp_seconds=timestamp_seconds,
                bounding_boxes=(
                    metadata.get("phone_boxes", [])
                    + metadata.get("person_boxes", [])
                ),
                frame_hash=file_sha256(frame_path),
                screenshot_metadata=metadata,
            )
        )

        self.db.commit()

    def _phone_state(
        self,
        interview_id: int,
        timestamp_seconds: float,
        observed_duration: float,
    ) -> tuple[float, int]:
        if observed_duration > 0:
            duration = observed_duration
        else:
            recent = self.db.query(BehaviorTimeline).filter(
                BehaviorTimeline.interview_id == interview_id,
                BehaviorTimeline.metric_name == "mobile_phone",
                BehaviorTimeline.timestamp_seconds >= max(0.0, timestamp_seconds - 15.0),
            ).order_by(BehaviorTimeline.timestamp_seconds.asc()).all()

            if recent:
                duration = max(0.0, timestamp_seconds - recent[0].timestamp_seconds)
            else:
                duration = 0.0

        repeated_count = (
            self.db.query(MisuseEvent)
            .filter(
                MisuseEvent.interview_id == interview_id,
                MisuseEvent.event_type == "mobile_phone",
            )
            .count()
            + 1
        )

        return duration, repeated_count

    def _max_conf(self, boxes: list, default: float = 0.0) -> float:
        return max(
            [float(b.get("confidence", 0.0)) for b in boxes],
            default=default,
        )


def save_upload_bytes(
    interview_id: int,
    filename: str,
    content: bytes,
    subdir: str = "misuse",
) -> str:
    base = Path(get_settings().upload_dir) / subdir / f"interview_{interview_id}"

    base.mkdir(parents=True, exist_ok=True)

    safe = filename.replace("/", "_").replace("\\", "_")

    path = base / safe

    path.write_bytes(content)

    return str(path)