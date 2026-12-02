# Architecture

The platform follows clean architecture and plugin-friendly AI boundaries.

## Runtime flow

1. Candidate uploads a resume.
2. `ResumeParserService` extracts text, entities, keywords, and structured profile sections.
3. Recruiter creates job/interview with a job description.
4. `JobMatchingService` embeds candidate profile + JD using Sentence-BERT and stores dimensional match scores.
5. Interview starts using a secure link token.
6. `QuestionGenerationService` generates each question based on resume, JD, previous answers, and current score.
7. Avatar provider speaks the generated question through Azure/HeyGen/D-ID/ElevenLabs adapter.
8. Candidate answers by text or voice. Voice is transcribed by Whisper adapter.
9. Text, audio, and video pipelines independently score the response.
10. `MultimodalInferenceService` optionally invokes a RecruitView-trained model and combines with rule scores.
11. Late fusion updates the per-question and overall score.
12. Recruiter dashboard and report APIs expose trends and analysis.

## AI module interface

All AI modules expose:

```python
class BaseAIModule(Protocol):
    name: str
    version: str
    def health(self) -> dict: ...
```

Modules communicate using DTOs and return serializable results. This means the upcoming Real-Time Misuse and Assistance Detection module can be added as a parallel analyzer without modifying scoring services.

## Data ownership

- Candidates can read/update only their profile, schedules, and interview room status.
- Recruiters can manage their own jobs/interviews and view associated evaluations.
- Administrators can manage users, logs, configs, and all interviews.

## Scalability

For production, split into services:

- `api-gateway/backend`: auth, user, job, interview orchestration.
- `ai-worker`: resume parsing, embeddings, analysis, report generation.
- `realtime-service`: Socket.IO/WebRTC signaling and live events.
- `storage-service`: encrypted document/video object storage.

Use Celery/RQ/Kafka for long-running video/audio analysis and model inference.
