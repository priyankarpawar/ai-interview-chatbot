from __future__ import annotations

from decimal import Decimal
from typing import Any, Sequence

from sqlalchemy.orm import Session

from models.job_model import Job
from ml.skill_gap import parse_skill_text, resolve_target_role, tokenize

EXPERIENCE_RANK = {
    "beginner": 0,
    "intermediate": 1,
    "advanced": 2,
}


def _normalize_experience(value: str | None) -> str:
    normalized = (value or "beginner").strip().lower()
    if normalized not in EXPERIENCE_RANK:
        return "beginner"
    return normalized


def _normalize_text(value: str | None) -> str:
    return (value or "").strip().lower()


def _salary_midpoint(min_salary: Decimal, max_salary: Decimal) -> float:
    return (float(min_salary) + float(max_salary)) / 2.0


def _match_score(student_skills: set[str], required_skills: list[str]) -> float:
    if not required_skills:
        return 0.0

    matched = len(student_skills.intersection(required_skills))
    return round(matched / len(required_skills), 2)


def _location_match(student_location: str | None, job_location: str | None) -> bool | None:
    preferred = _normalize_text(student_location)
    if not preferred:
        return None

    job_value = _normalize_text(job_location)
    if not job_value:
        return False

    if preferred == job_value:
        return True

    preferred_tokens = tokenize(preferred)
    job_tokens = tokenize(job_value)
    return bool(preferred_tokens.intersection(job_tokens))


def _work_mode_match(student_mode: str | None, job_mode: str | None) -> bool | None:
    preferred = _normalize_text(student_mode)
    if not preferred:
        return None

    job_value = _normalize_text(job_mode)
    if not job_value:
        return False

    return preferred == job_value


def _company_type_match(student_type: str | None, job_type: str | None) -> bool | None:
    preferred = _normalize_text(student_type)
    if not preferred:
        return None

    job_value = _normalize_text(job_type)
    if not job_value:
        return False

    return preferred == job_value


def _salary_floor_match(student_min_salary: Decimal | float | int | str | None, job_max_salary: Decimal) -> bool | None:
    if student_min_salary is None or student_min_salary == "":
        return None

    try:
        preferred_min = float(student_min_salary)
    except (TypeError, ValueError):
        return None

    if preferred_min <= 0:
        return None

    return float(job_max_salary) >= preferred_min


def _preference_alignment_score(flags: dict[str, bool | None]) -> tuple[float, int, int]:
    active = [value for value in flags.values() if value is not None]
    if not active:
        return 0.0, 0, 0

    matched = sum(1 for value in active if value)
    return round(matched / len(active), 2), matched, len(active)


def recommend_jobs_from_jobs(
    student_skills: str | None,
    student_experience_level: str | None,
    jobs: Sequence[Job],
    preferred_role: str | None,
    limit: int = 10,
    preferred_location: str | None = None,
    preferred_work_mode: str | None = None,
    preferred_company_type: str | None = None,
    preferred_min_salary: Decimal | float | int | str | None = None,
) -> dict[str, Any]:
    if limit < 1:
        raise ValueError("limit must be at least 1")

    normalized_student_skills = set(parse_skill_text(student_skills))
    student_exp = _normalize_experience(student_experience_level)

    resolved_role_title: str | None = None
    resolution_mode: str | None = None
    preferred_key: str | None = None

    if preferred_role and preferred_role.strip():
        try:
            resolution = resolve_target_role(jobs, preferred_role)
            resolved_role_title = resolution["target_role"]
            resolution_mode = resolution["resolution_mode"]
            preferred_key = resolved_role_title.strip().lower()
        except ValueError:
            resolved_role_title = None
            resolution_mode = "unresolved"
            preferred_key = None

    ranked: list[dict[str, Any]] = []

    for job in jobs:
        required_skills = parse_skill_text(job.required_skills)
        score = _match_score(normalized_student_skills, required_skills)

        if score <= 0:
            continue

        missing_skills = sorted(skill for skill in required_skills if skill not in normalized_student_skills)
        experience_level = _normalize_experience(job.experience_level)
        experience_distance = abs(EXPERIENCE_RANK[experience_level] - EXPERIENCE_RANK[student_exp])
        role_priority = preferred_key is not None and job.job_title.strip().lower() == preferred_key

        preference_flags = {
            "location": _location_match(preferred_location, getattr(job, "location", None)),
            "work_mode": _work_mode_match(preferred_work_mode, getattr(job, "work_mode", None)),
            "company_type": _company_type_match(preferred_company_type, getattr(job, "company_type", None)),
            "salary_floor": _salary_floor_match(preferred_min_salary, job.max_salary),
        }
        preference_score, preference_matched, preference_total = _preference_alignment_score(preference_flags)

        ranked.append(
            {
                "id": job.id,
                "job_title": job.job_title,
                "required_skills": required_skills,
                "missing_skills": missing_skills,
                "match_score": score,
                "min_salary": float(job.min_salary),
                "max_salary": float(job.max_salary),
                "experience_level": experience_level,
                "location": getattr(job, "location", None),
                "work_mode": getattr(job, "work_mode", None),
                "company_type": getattr(job, "company_type", None),
                "role_priority": role_priority,
                "preference_score": preference_score,
                "preference_alignment": preference_flags,
                "_sort_preference_matched": preference_matched,
                "_sort_preference_total": preference_total,
                "_sort_experience_distance": experience_distance,
                "_sort_salary_mid": _salary_midpoint(job.min_salary, job.max_salary),
            }
        )

    ranked.sort(
        key=lambda item: (
            -int(item["role_priority"]),
            -item["match_score"],
            -item["preference_score"],
            -item["_sort_preference_matched"],
            item["_sort_experience_distance"],
            -item["_sort_salary_mid"],
            item["job_title"].lower(),
            item["id"],
        )
    )

    top_results = ranked[:limit]
    for row in top_results:
        row.pop("_sort_preference_matched", None)
        row.pop("_sort_preference_total", None)
        row.pop("_sort_experience_distance", None)
        row.pop("_sort_salary_mid", None)

    return {
        "target_role": resolved_role_title,
        "resolution_mode": resolution_mode,
        "total_jobs_evaluated": len(jobs),
        "recommendations": top_results,
    }


def recommend_jobs_for_student(
    db_session: Session,
    student_profile: Any,
    limit: int = 10,
) -> dict[str, Any]:
    if student_profile is None:
        raise ValueError("Complete profile first.")

    if not student_profile.skills:
        raise ValueError("Please add your skills in profile before getting recommendations.")

    jobs = db_session.query(Job).all()
    if not jobs:
        raise ValueError("No jobs found. Add jobs first.")

    return recommend_jobs_from_jobs(
        student_skills=student_profile.skills,
        student_experience_level=student_profile.experience_level,
        jobs=jobs,
        preferred_role=student_profile.preferred_role,
        limit=limit,
        preferred_location=getattr(student_profile, "preferred_location", None),
        preferred_work_mode=getattr(student_profile, "preferred_work_mode", None),
        preferred_company_type=getattr(student_profile, "preferred_company_type", None),
        preferred_min_salary=getattr(student_profile, "preferred_min_salary", None),
    )
