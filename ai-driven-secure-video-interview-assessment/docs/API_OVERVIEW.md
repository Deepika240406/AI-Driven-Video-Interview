# API Overview

Base URL: `/api/v1`

## Auth

- `POST /auth/register`
- `POST /auth/login`
- `POST /auth/refresh`
- `POST /auth/verify-email`
- `GET /auth/me`

## Resumes

- `POST /resumes/upload` candidate resume upload and parse
- `GET /resumes/me` candidate parsed profile
- `GET /resumes/{candidate_id}` recruiter/admin profile access

## Jobs

- `POST /jobs/` create job posting with JD
- `GET /jobs/` list recruiter jobs
- `POST /jobs/{job_id}/match/{candidate_id}` compute resume/JD match

## Interviews

- `POST /interviews/` schedule interview
- `GET /interviews/` list role-specific interviews
- `GET /interviews/link/{secure_token}` validate candidate secure link
- `POST /interviews/{interview_id}/start`
- `POST /interviews/{interview_id}/next-question`
- `POST /interviews/{interview_id}/responses`
- `POST /interviews/{interview_id}/complete`

## Evaluation

- `POST /evaluations/{response_id}/analyze`
- `GET /evaluations/interviews/{interview_id}`

## Dashboards & reports

- `GET /dashboards/recruiter/interviews/{interview_id}`
- `GET /dashboards/admin/summary`
- `GET /reports/interviews/{interview_id}/pdf`
