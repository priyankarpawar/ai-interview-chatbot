from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_role
from app.db.models import Application, Course, Job, JobRole, RoleSkill, SkillGapAnalysis, StudentProfile, User
from app.schemas.student import (
    JobApplicationOut,
    RecommendedJobOut,
    SkillGapResponse,
    StudentProfileOut,
    StudentProfileUpdate,
)
from app.services.matching import compute_match_score, parse_skills

router = APIRouter()


@router.get("/profile", response_model=StudentProfileOut)
def get_student_profile(
    current_user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> StudentProfile:
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found.")
    return profile


@router.put("/profile", response_model=StudentProfileOut)
def update_student_profile(
    payload: StudentProfileUpdate,
    current_user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> StudentProfile:
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    data = payload.model_dump(exclude_unset=True)

    if profile is None:
        profile = StudentProfile(user_id=current_user.id, **data)
        db.add(profile)
    else:
        for field, value in data.items():
            setattr(profile, field, value)

    db.commit()
    db.refresh(profile)
    return profile


@router.get("/skill-gap", response_model=SkillGapResponse)
def get_skill_gap(
    current_user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> SkillGapResponse:
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complete profile first.")

    if not profile.preferred_job_role:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="preferred_job_role is required in profile.",
        )

    role = db.query(JobRole).filter(JobRole.role_name == profile.preferred_job_role).first()
    if role is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Target role '{profile.preferred_job_role}' not found.",
        )

    required_mappings = (
        db.query(RoleSkill)
        .filter(RoleSkill.role_id == role.id)
        .join(RoleSkill.skill)
        .all()
    )
    required_skill_names = [mapping.skill.skill_name for mapping in required_mappings]

    student_skills = parse_skills([profile.skills, profile.programming_languages, profile.tools])
    missing_skills = [name for name in required_skill_names if name.lower() not in student_skills]

    recommended_courses: list[str] = []
    if missing_skills:
        skill_name_to_id = {mapping.skill.skill_name: mapping.skill.id for mapping in required_mappings}
        missing_ids = [skill_name_to_id[name] for name in missing_skills if name in skill_name_to_id]
        courses = db.query(Course).filter(Course.skill_id.in_(missing_ids)).limit(10).all()
        recommended_courses = [f"{course.course_name} ({course.platform or 'Self-paced'})" for course in courses]

    history = SkillGapAnalysis(
        student_id=current_user.id,
        target_role=role.role_name,
        missing_skills=", ".join(missing_skills),
        recommended_courses=", ".join(recommended_courses),
    )
    db.add(history)
    db.commit()

    return SkillGapResponse(
        target_role=role.role_name,
        current_skills=sorted(student_skills),
        missing_skills=missing_skills,
        recommended_courses=recommended_courses,
    )


@router.get("/recommended-jobs", response_model=list[RecommendedJobOut])
def get_recommended_jobs(
    current_user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> list[RecommendedJobOut]:
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complete profile first.")

    student_skills = parse_skills([profile.skills, profile.programming_languages, profile.tools])
    jobs = db.query(Job).all()

    ranked: list[RecommendedJobOut] = []
    for job in jobs:
        required = parse_skills([job.required_skills])
        score = compute_match_score(student_skills, required)
        if score == 0:
            continue
        ranked.append(
            RecommendedJobOut(
                id=job.id,
                job_title=job.job_title,
                company=job.company,
                location=job.location,
                salary_range=job.salary_range,
                job_link=job.job_link,
                match_score=score,
            )
        )

    ranked.sort(key=lambda item: item.match_score, reverse=True)
    return ranked[:10]


@router.post("/jobs/{job_id}/apply", response_model=JobApplicationOut, status_code=status.HTTP_201_CREATED)
def apply_for_job(
    job_id: int,
    current_user: User = Depends(require_role("student")),
    db: Session = Depends(get_db),
) -> Application:
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complete profile first.")

    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

    application = Application(student_id=current_user.id, job_id=job.id, status="applied")
    db.add(application)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already applied for this job.",
        )

    db.refresh(application)
    return application
