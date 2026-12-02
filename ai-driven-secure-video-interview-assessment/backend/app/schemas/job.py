from pydantic import BaseModel, Field


class JobCreate(BaseModel):
    title: str = Field(min_length=2)
    department: str | None = None
    location: str | None = None
    description: str = Field(min_length=10)
    required_skills: list[str] = []
    min_experience_years: float = 0.0


class JobRead(JobCreate):
    id: int
    recruiter_id: int
    status: str
    model_config = {"from_attributes": True}


class JobMatchRead(BaseModel):
    id: int
    job_id: int
    candidate_id: int
    skill_match: float
    experience_match: float
    education_match: float
    certification_match: float
    overall_match: float
    explanation: dict
    model_config = {"from_attributes": True}
