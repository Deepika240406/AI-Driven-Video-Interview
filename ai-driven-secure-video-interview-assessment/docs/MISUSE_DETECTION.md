# Real-Time Misuse and Assistance Detection

This phase is additive. It does not modify the Phase 1 interview evaluation pipeline. The avatar, adaptive question generation, response handling, and multimodal performance scoring continue as before. Misuse detection runs in a separate background worker pool and stores integrity results independently.

## Modules

- Eye gaze detection: MediaPipe Iris + OpenCV, rolling 10-second look-away windows.
- Blink detection: MediaPipe Face Mesh + Eye Aspect Ratio.
- Head pose: MediaPipe Face Mesh + OpenCV SolvePnP yaw/pitch/roll.
- Head rigidity: movement variance over time.
- Mobile phone detection: YOLOv11 COCO pretrained model.
- Additional person detection: YOLOv11 COCO pretrained model.
- Long pause and background noise: Whisper/VAD/librosa adapters.
- Speech consistency: Whisper transcript + Sentence Transformers semantic/style consistency.
- Response delay: avatar-finished to candidate-started latency.
- Gaze fixation: same external gaze direction for extended duration.
- Lip-sync verification: SyncNet-compatible pretrained adapter.

## Central engines

- `ThresholdEngine`: reads configurable thresholds from `backend/app/config/misuse_thresholds.json` and DB overrides.
- `PenaltyEngine`: stores all misuse events and penalty logs independently from performance scores.
- `BTIEngine`: computes `BTI = max(0, 100 - total_penalty_score)`.
- `IntegrityDashboardService`: recruiter-only dashboard data.
- `IntegrityReportingService`: downloadable PDF report.

## Score separation

The platform displays:

- Performance Score: Phase 1 competence score.
- Total Penalty Score: sum of integrity penalties.
- Behavioral Trustworthiness Index: 100 - total penalties.
- Final Interview Score: Performance Score - Total Penalty Score.

The Phase 1 performance score is never overwritten.

## Training the core behavior classifier

The provided dataset has been copied into the project at:

```text
data/datasets/Students suspicious behaviors detection dataset_V1.csv
```

It contains 5,500 rows and 38 columns, including face landmarks, hand/object interaction, head pose, phone presence, gaze direction, pupil coordinates, and `label`.

Train the classifier with:

```bash
cd ai-driven-secure-video-interview-assessment
pip install -r ai_service/requirements.txt
python -m ai_service.training.train_student_suspicious_behavior \
  --data-root "data/datasets/Students suspicious behaviors detection dataset_V1.csv" \
  --feature-mode tabular \
  --output ai_service/artifacts/student_suspicious_behavior.joblib
```

A trained artifact has already been generated at:

```text
ai_service/artifacts/student_suspicious_behavior.joblib
```

Training results from the provided CSV:

```text
Accuracy:    0.9973
F1 weighted: 0.9973
Confusion matrix: [[575, 1], [2, 522]]
Best model: RandomForestClassifier
Best params: n_estimators=250, max_depth=None
```

Supported alternative local layouts are still available:

```text
/data/student-suspicious-behaviour/
  normal/*.jpg
  suspicious/*.jpg
```

or:

```text
metadata.csv  # path,label plus optional behavioral metric columns
```

If the dataset is hosted on Hugging Face, pass its exact dataset id:

```bash
python -m ai_service.training.train_student_suspicious_behavior \
  --hf-dataset <owner/student-suspicious-behaviour-dataset> \
  --output ai_service/artifacts/student_suspicious_behavior.joblib
```

## REST endpoints

Base prefix: `/api/v1/misuse`

- `POST /interviews/{id}/sessions/start`
- `POST /interviews/{id}/sessions/stop`
- `POST /interviews/{id}/observations`
- `POST /interviews/{id}/frames`
- `POST /interviews/{id}/audio`
- `POST /interviews/{id}/response-delay`
- `POST /interviews/{id}/speech-consistency`
- `GET /interviews/{id}/events`
- `GET /interviews/{id}/penalties`
- `GET /interviews/{id}/bti`
- `GET /interviews/{id}/dashboard`
- `GET /interviews/{id}/report/pdf`
- `GET /thresholds`
- `PUT /thresholds/{key}`
