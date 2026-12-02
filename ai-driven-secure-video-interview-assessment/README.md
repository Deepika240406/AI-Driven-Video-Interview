# AI-Driven Secure Video Interview Assessment

Enterprise-grade modular recruitment platform with React/TypeScript frontend, FastAPI backend, PostgreSQL persistence, and pluggable AI services for resume parsing, job matching, adaptive AI interviews, avatar/TTS integration, multimodal scoring, dashboards, and reports.

> This repository is designed as a production-ready clean-architecture starter. Heavy AI integrations (OpenAI/Azure/ElevenLabs/HeyGen/D-ID, RecruitView-trained model artifacts) are abstracted behind service interfaces with deterministic local fallbacks so the platform can run in development without paid credentials.

## Architecture

```text
frontend/ React + TypeScript + Tailwind + ShadCN-style UI + Router + Axios + Socket.IO + Recharts
backend/  FastAPI + SQLAlchemy + PostgreSQL + JWT + Alembic + REST + Socket.IO events
ai_service/ Training/inference package for RecruitView multimodal model and reusable pipelines
docs/     API, AI module contracts, deployment and extension notes
```

### Clean architecture boundaries

- **API layer**: FastAPI routers and schemas only.
- **Application/services layer**: authentication, resume parsing, matching, adaptive questioning, avatar, evaluation, reports.
- **Domain/data layer**: SQLAlchemy entities and repositories.
- **AI layer**: independent adapters and pipelines; new modules can be added by implementing `BaseAIModule` without changing the interview pipeline.
- **Frontend layer**: role-based screens and dashboards consuming REST APIs.

## Features implemented

- Recruiter, Candidate, Administrator roles.
- JWT access + refresh tokens, password hashing, email verification token flow, RBAC dependencies.
- Job creation with JD upload/text, interview schedule, secure interview links.
- Resume upload and parsing for PDF/DOCX with optional PyMuPDF/pdfplumber/python-docx, spaCy NER, KeyBERT keywords.
- Structured candidate profile storage fields: contact, education, skills, languages, internships, projects, certifications, experience, achievements.
- Resume/JD semantic matching with Sentence-BERT `all-mpnet-base-v2` when installed, TF-IDF fallback in development.
- Adaptive question generation using LLM provider interface and local fallback; difficulty routing: >80 advanced, 50-80 intermediate, <50 beginner.
- Avatar/TTS integration abstraction for Azure Avatar, HeyGen, D-ID, Azure Speech, ElevenLabs.
- Text, audio, video analysis services with the specified formulas and late-fusion score.
- RecruitView model training/inference scaffolding for video + audio + transcript labels.
- Recruiter dashboard with profile, match %, question analysis, trend/radar/bar/line charts, PDF report endpoint.
- Candidate dashboard and interview room with camera/microphone check and text/voice answer capture.
- Admin dashboard for users, interviews, logs, and configs.
- REST APIs with validation, logging, exception handlers, Swagger docs.
- Docker Compose for local PostgreSQL + backend + frontend.

## Quick start

### 1. Configure environment

```bash
cp .env.example .env
```

Set provider keys only if you want live LLM/avatar/TTS integrations. Local fallbacks work without keys.

### 2. Run with Docker

```bash
docker compose up --build
```

- Frontend: http://localhost:5173
- Backend API: http://localhost:8000
- Swagger: http://localhost:8000/docs
- PostgreSQL: localhost:5432

### 3. Run backend locally

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e .
alembic upgrade head
uvicorn app.main:asgi_app --reload
```

### 4. Run frontend locally

```bash
cd frontend
npm install
npm run dev
```

## Default roles

Create users through `/api/v1/auth/register` with one of:

- `RECRUITER`
- `CANDIDATE`
- `ADMIN`

For production, restrict admin creation through an invitation flow or a bootstrap script.

## AI scoring formulas

- `Text Score = Depth*0.35 + Clarity*0.25 + Examples*0.20 + Relevance*0.20`
- `Audio Score = Confidence*0.40 + Tone*0.30 + Speech Rate*0.30`
- `Video Score = Eye Contact*0.40 + Posture*0.30 + Facial Expression*0.30`
- `Performance Score = Text*0.50 + Audio*0.20 + Video*0.30`

Classification:

- 80-100: Excellent
- 50-79: Good
- Below 50: Needs Improvement

## RecruitView training

The training scaffold supports the Hugging Face dataset directly:

```python
from datasets import load_dataset

ds = load_dataset("AI4A-lab/RecruitView")
```

Install the AI-service training dependencies and export an artifact manifest:

```bash
pip install -r ai_service/requirements.txt
cd ai_service
python training/train_recruitview.py \
  --hf-dataset AI4A-lab/RecruitView \
  --output artifacts/recruitview_multimodal.pt
```

You can also train from a local copy:

```text
/data/recruitview/
  metadata.csv  # video_path,audio_path,transcript,confidence,speaking_skills,answer_quality,overall_score
  videos/
  audio/
```

```bash
cd ai_service
python training/train_recruitview.py --data-root /data/recruitview --output artifacts/recruitview_multimodal.pt
```

The backend reads `MULTIMODAL_MODEL_PATH` and falls back to rule-based scoring until a real trained model artifact is available.

## Extension: Real-Time Misuse and Assistance Detection

The interview evaluation pipeline accepts modular post-response analyzers. Add a new service under `backend/app/services/misuse_detection.py`, register it through `AIModuleRegistry`, and consume its output in a separate endpoint or websocket stream. Existing text/audio/video scoring remains unchanged.

## Security notes

- Use HTTPS and secure cookies in production.
- Store uploads in S3/Azure Blob/GCS, not local disk.
- Enable malware scanning for documents and videos.
- Rotate refresh tokens; revoke on logout or suspicious behavior.
- Use object-level authorization for candidates/interviews.
- Put avatar/LLM/TTS keys in a secrets manager.

## Repository map

See `docs/ARCHITECTURE.md` and `docs/API_OVERVIEW.md` for deeper technical documentation.

## Phase 2: Real-Time Misuse and Assistance Detection

This repository now includes an additive integrity-monitoring module that runs independently from the completed interview performance evaluation pipeline. It does **not** overwrite the Phase 1 performance score.

New backend modules:

- `backend/app/models/misuse.py`
- `backend/app/services/misuse/threshold_engine.py`
- `backend/app/services/misuse/penalty_engine.py`
- `backend/app/services/misuse/bti_engine.py`
- `backend/app/services/misuse/behavior_analysis_service.py`
- `backend/app/api/v1/endpoints/misuse.py`

New database tables:

- `misuse_events`
- `penalty_logs`
- `behavior_timeline`
- `behavioral_trustworthiness_index`
- `threshold_configurations`
- `captured_screenshots`
- `integrity_reports`

Integrity scoring is separated as:

```text
BTI = max(0, 100 - Total Penalty Score)
Final Interview Score = Performance Score - Total Penalty Score
```

Recruiters see all four values independently:

- Performance Score
- Total Penalty Score
- Behavioral Trustworthiness Index
- Final Interview Score

The threshold configuration lives in:

```text
backend/app/config/misuse_thresholds.json
```

and can be overridden through admin APIs under:

```text
/api/v1/misuse/thresholds
```

The provided CSV dataset has been saved at:

```text
data/datasets/Students suspicious behaviors detection dataset_V1.csv
```

The trained suspicious-behavior model artifact has been generated at:

```text
ai_service/artifacts/student_suspicious_behavior.joblib
```

See `docs/MISUSE_DETECTION.md` for module details, API endpoints, training metrics, and Student Suspicious Behaviour Dataset training instructions.
