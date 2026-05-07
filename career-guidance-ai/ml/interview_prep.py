from __future__ import annotations

from typing import Any, Sequence

from sqlalchemy.orm import Session

from models.job_model import Job
from ml.skill_gap import aggregate_required_skills, parse_skill_text, resolve_target_role


def _build_skill_questions(skill: str) -> list[dict[str, str]]:
    return [
        {
            "category": "technical",
            "question": f"Explain the core concepts of {skill} and where you have used it.",
            "focus": f"Fundamentals and practical understanding of {skill}.",
        },
        {
            "category": "practical",
            "question": f"Design a small project feature that uses {skill} end-to-end.",
            "focus": f"Problem-solving and implementation depth in {skill}.",
        },
    ]


def _behavioral_questions(target_role: str) -> list[dict[str, str]]:
    return [
        {
            "category": "behavioral",
            "question": f"Why do you want to work as a {target_role}?",
            "focus": "Role motivation and clarity.",
        },
        {
            "category": "behavioral",
            "question": "Describe a time you handled a difficult bug or project blocker.",
            "focus": "Ownership, debugging, and communication.",
        },
        {
            "category": "behavioral",
            "question": "How do you prioritize tasks when deadlines are tight?",
            "focus": "Planning and execution discipline.",
        },
    ]


def generate_interview_prep_from_jobs(
    *,
    requested_role: str,
    student_skills: str | None,
    jobs: Sequence[Job],
    limit: int = 12,
) -> dict[str, Any]:
    if not jobs:
        raise ValueError("No jobs found. Add jobs first.")
    if limit < 1:
        raise ValueError("limit must be at least 1.")

    resolution = resolve_target_role(jobs, requested_role)
    target_role = resolution["target_role"]
    matched_jobs = resolution["matched_jobs"]

    required_skills = aggregate_required_skills(matched_jobs)
    student_skill_set = set(parse_skill_text(student_skills))
    matched_skills = [skill for skill in required_skills if skill in student_skill_set]
    missing_skills = [skill for skill in required_skills if skill not in student_skill_set]

    prioritized_skills = missing_skills + [skill for skill in matched_skills if skill not in missing_skills]

    questions: list[dict[str, str]] = []
    for skill in prioritized_skills:
        questions.extend(_build_skill_questions(skill))

    questions.extend(_behavioral_questions(target_role))
    questions = questions[:limit]

    return {
        "target_role": target_role,
        "resolution_mode": resolution["resolution_mode"],
        "required_skills": required_skills,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "question_count": len(questions),
        "questions": questions,
        "tips": [
            "Answer with one real project or internship example whenever possible.",
            "Use STAR format for behavioral questions.",
            "End every answer with measurable outcomes.",
        ],
    }


def generate_interview_prep_for_student(
    *,
    db_session: Session,
    student_profile: Any,
    role_override: str | None = None,
    limit: int = 12,
) -> dict[str, Any]:
    if student_profile is None:
        raise ValueError("Complete profile first.")

    if not student_profile.skills:
        raise ValueError("Please add your skills in profile before interview prep.")

    requested_role = (role_override or student_profile.preferred_role or "").strip()
    if not requested_role:
        raise ValueError("Preferred role is required in profile.")

    jobs = db_session.query(Job).all()
    return generate_interview_prep_from_jobs(
        requested_role=requested_role,
        student_skills=student_profile.skills,
        jobs=jobs,
        limit=limit,
    )
