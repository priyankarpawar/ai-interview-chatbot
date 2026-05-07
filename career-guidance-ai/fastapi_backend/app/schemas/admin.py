from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class JobCreate(BaseModel):
    job_title: str
    company: str | None = None
    location: str | None = None
    required_skills: str | None = None
    salary_range: str | None = None
    job_link: str | None = None


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_title: str
    company: str | None = None
    location: str | None = None
    required_skills: str | None = None
    salary_range: str | None = None
    job_link: str | None = None
    created_at: datetime


class JobRoleCreate(BaseModel):
    role_name: str
    description: str | None = None
    average_salary: float | None = None
    growth_rate: float | None = None


class JobRoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role_name: str
    description: str | None = None
    average_salary: float | None = None
    growth_rate: float | None = None


class SkillCreate(BaseModel):
    skill_name: str
    category: str | None = None
    description: str | None = None


class SkillOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    skill_name: str
    category: str | None = None
    description: str | None = None


class CourseCreate(BaseModel):
    course_name: str
    platform: str | None = None
    skill_id: int | None = None
    course_link: str | None = None
    duration: str | None = None


class CourseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_name: str
    platform: str | None = None
    skill_id: int | None = None
    course_link: str | None = None
    duration: str | None = None


class StudentSummary(BaseModel):
    id: int
    name: str
    email: str
    profile_completed: bool


class StudentProfileAdminOut(BaseModel):
    user_id: int
    student_name: str
    student_email: str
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
    github_link: str | None = None
    linkedin_link: str | None = None
    career_interest: str | None = None
    preferred_job_role: str | None = None
    created_at: datetime | None = None


class SkillGapReportOut(BaseModel):
    report_id: int
    student_id: int
    student_name: str
    student_email: str
    target_role: str
    missing_skills: str | None = None
    recommended_courses: str | None = None
    created_at: datetime


class AnalyticsOut(BaseModel):
    total_students: int
    total_admins: int
    total_jobs: int
    total_applications: int
    students_with_profile: int
