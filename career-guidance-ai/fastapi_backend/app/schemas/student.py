from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, HttpUrl


class StudentProfileBase(BaseModel):
    phone: str | None = None
    date_of_birth: date | None = None
    college_name: str | None = None
    degree: str | None = None
    branch: str | None = None
    current_year: int | None = None
    cgpa: float | None = None
    skills: str | None = None
    programming_languages: str | None = None
    tools: str | None = None
    projects: str | None = None
    github_link: HttpUrl | None = None
    linkedin_link: HttpUrl | None = None
    career_interest: str | None = None
    preferred_job_role: str | None = None


class StudentProfileUpdate(StudentProfileBase):
    pass


class StudentProfileOut(StudentProfileBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    created_at: datetime


class SkillGapResponse(BaseModel):
    target_role: str
    current_skills: list[str]
    missing_skills: list[str]
    recommended_courses: list[str]


class RecommendedJobOut(BaseModel):
    id: int
    job_title: str
    company: str | None = None
    location: str | None = None
    salary_range: str | None = None
    job_link: str | None = None
    match_score: float


class JobApplicationOut(BaseModel):
    id: int
    student_id: int
    job_id: int
    status: str
    applied_at: datetime
