from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_role
from app.db.models import (
    Application,
    Course,
    Job,
    JobRole,
    Skill,
    SkillGapAnalysis,
    StudentProfile,
    User,
)
from app.schemas.admin import (
    AnalyticsOut,
    CourseCreate,
    CourseOut,
    JobCreate,
    JobOut,
    JobRoleCreate,
    JobRoleOut,
    SkillCreate,
    SkillGapReportOut,
    SkillOut,
    StudentProfileAdminOut,
    StudentSummary,
)

router = APIRouter()


@router.post("/job-roles", response_model=JobRoleOut, status_code=status.HTTP_201_CREATED)
def create_job_role(
    payload: JobRoleCreate,
    _: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> JobRole:
    existing = db.query(JobRole).filter(func.lower(JobRole.role_name) == payload.role_name.lower()).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Job role already exists.")

    role = JobRole(**payload.model_dump())
    db.add(role)
    db.commit()
    db.refresh(role)
    return role


@router.post("/skills", response_model=SkillOut, status_code=status.HTTP_201_CREATED)
def create_skill(
    payload: SkillCreate,
    _: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> Skill:
    existing = db.query(Skill).filter(func.lower(Skill.skill_name) == payload.skill_name.lower()).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Skill already exists.")

    skill = Skill(**payload.model_dump())
    db.add(skill)
    db.commit()
    db.refresh(skill)
    return skill


@router.post("/courses", response_model=CourseOut, status_code=status.HTTP_201_CREATED)
def create_course(
    payload: CourseCreate,
    _: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> Course:
    if payload.skill_id is not None and db.get(Skill, payload.skill_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="skill_id not found.")

    course = Course(**payload.model_dump())
    db.add(course)
    db.commit()
    db.refresh(course)
    return course


@router.get("/jobs", response_model=list[JobOut])
def list_jobs(
    _: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[Job]:
    return db.query(Job).order_by(Job.created_at.desc()).all()


@router.get("/skills", response_model=list[SkillOut])
def list_skills(
    _: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[Skill]:
    return db.query(Skill).order_by(Skill.skill_name.asc()).all()


@router.get("/courses", response_model=list[CourseOut])
def list_courses(
    _: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[Course]:
    return db.query(Course).order_by(Course.id.desc()).all()


@router.post("/jobs", response_model=JobOut, status_code=status.HTTP_201_CREATED)
def create_job(
    payload: JobCreate,
    _: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> Job:
    job = Job(**payload.model_dump())
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


@router.get("/students", response_model=list[StudentSummary])
def list_students(
    _: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[StudentSummary]:
    students = db.query(User).filter(User.role == "student").all()
    profile_user_ids = {
        user_id for (user_id,) in db.query(StudentProfile.user_id).all()
    }
    return [
        StudentSummary(
            id=student.id,
            name=student.name,
            email=student.email,
            profile_completed=student.id in profile_user_ids,
        )
        for student in students
    ]


@router.delete("/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(
    job_id: int,
    _: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> Response:
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    db.delete(job)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/student-profiles", response_model=list[StudentProfileAdminOut])
def list_student_profiles(
    _: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[StudentProfileAdminOut]:
    rows = (
        db.query(User, StudentProfile)
        .outerjoin(StudentProfile, StudentProfile.user_id == User.id)
        .filter(User.role == "student")
        .order_by(User.id.desc())
        .all()
    )

    response: list[StudentProfileAdminOut] = []
    for user, profile in rows:
        response.append(
            StudentProfileAdminOut(
                user_id=user.id,
                student_name=user.name,
                student_email=user.email,
                phone=profile.phone if profile else None,
                date_of_birth=profile.date_of_birth if profile else None,
                college_name=profile.college_name if profile else None,
                degree=profile.degree if profile else None,
                branch=profile.branch if profile else None,
                current_year=profile.current_year if profile else None,
                cgpa=float(profile.cgpa) if profile and profile.cgpa is not None else None,
                skills=profile.skills if profile else None,
                programming_languages=profile.programming_languages if profile else None,
                tools=profile.tools if profile else None,
                projects=profile.projects if profile else None,
                github_link=profile.github_link if profile else None,
                linkedin_link=profile.linkedin_link if profile else None,
                career_interest=profile.career_interest if profile else None,
                preferred_job_role=profile.preferred_job_role if profile else None,
                created_at=profile.created_at if profile else None,
            )
        )
    return response


@router.get("/skill-gap-reports", response_model=list[SkillGapReportOut])
def list_skill_gap_reports(
    _: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[SkillGapReportOut]:
    rows = (
        db.query(SkillGapAnalysis, User)
        .join(User, User.id == SkillGapAnalysis.student_id)
        .order_by(SkillGapAnalysis.created_at.desc())
        .all()
    )
    return [
        SkillGapReportOut(
            report_id=report.id,
            student_id=user.id,
            student_name=user.name,
            student_email=user.email,
            target_role=report.target_role,
            missing_skills=report.missing_skills,
            recommended_courses=report.recommended_courses,
            created_at=report.created_at,
        )
        for report, user in rows
    ]


@router.get("/analytics", response_model=AnalyticsOut)
def get_analytics(
    _: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> AnalyticsOut:
    total_students = db.query(func.count(User.id)).filter(User.role == "student").scalar() or 0
    total_admins = db.query(func.count(User.id)).filter(User.role == "admin").scalar() or 0
    total_jobs = db.query(func.count(Job.id)).scalar() or 0
    total_applications = db.query(func.count(Application.id)).scalar() or 0
    students_with_profile = (
        db.query(func.count(StudentProfile.id))
        .join(User, User.id == StudentProfile.user_id)
        .filter(User.role == "student")
        .scalar()
        or 0
    )

    return AnalyticsOut(
        total_students=total_students,
        total_admins=total_admins,
        total_jobs=total_jobs,
        total_applications=total_applications,
        students_with_profile=students_with_profile,
    )
