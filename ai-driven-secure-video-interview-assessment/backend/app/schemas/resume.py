from pydantic import BaseModel, EmailStr


class CandidateProfileRead(BaseModel):
    id: int
    user_id: int
    parsed_name: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    summary: str | None = None
    education: list = []
    technical_skills: list = []
    programming_languages: list = []
    internships: list = []
    projects: list = []
    certifications: list = []
    work_experience: list = []
    achievements: list = []
    keywords: list = []
    years_experience: float = 0.0

    model_config = {"from_attributes": True}


class ResumeParseResponse(BaseModel):
    profile: CandidateProfileRead
    raw_text_preview: str
