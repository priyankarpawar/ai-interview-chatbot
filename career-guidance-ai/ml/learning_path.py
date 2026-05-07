from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from ml.skill_gap import analyze_skill_gap_for_student

DEFAULT_SKILL_RESOURCES: dict[str, list[str]] = {
    "python": [
        "Complete 15-20 Python problem-solving exercises",
        "Build one mini automation script and publish in GitHub",
    ],
    "sql": [
        "Practice joins, CTEs, and window functions on sample datasets",
        "Write 20 business-style SQL interview queries",
    ],
    "flask": [
        "Build a REST API with CRUD and authentication",
        "Deploy Flask app and document API endpoints",
    ],
    "power bi": [
        "Build 2 dashboards with KPIs and drill-through",
        "Practice DAX measures for aggregations and trends",
    ],
    "machine learning": [
        "Train baseline models and compare metrics",
        "Explain bias-variance tradeoff with one project example",
    ],
    "statistics": [
        "Revise distributions, hypothesis testing, and confidence intervals",
        "Solve 15 applied statistics questions from real datasets",
    ],
}


def _skill_resource_items(skill: str) -> list[str]:
    fallback = [
        f"Revise {skill} fundamentals and core interview concepts",
        f"Build one portfolio task focused on {skill}",
    ]
    return DEFAULT_SKILL_RESOURCES.get(skill, fallback)


def _chunk_skills(skills: list[str], chunk_size: int) -> list[list[str]]:
    chunk_size = max(1, chunk_size)
    chunks: list[list[str]] = []
    for index in range(0, len(skills), chunk_size):
        chunks.append(skills[index : index + chunk_size])
    return chunks


def _build_weekly_plan(missing_skills: list[str], total_weeks: int) -> list[dict[str, Any]]:
    if not missing_skills:
        return []

    total_weeks = max(1, total_weeks)
    chunk_size = max(1, round(len(missing_skills) / total_weeks))
    grouped_skills = _chunk_skills(missing_skills, chunk_size)

    weekly_plan: list[dict[str, Any]] = []
    for week_number, skills in enumerate(grouped_skills, start=1):
        activities = []
        for skill in skills:
            activities.append(
                {
                    "skill": skill,
                    "activities": _skill_resource_items(skill),
                }
            )

        weekly_plan.append(
            {
                "week": week_number,
                "focus_skills": skills,
                "deliverable": f"Publish progress notes and one mini artifact for week {week_number}.",
                "activities": activities,
            }
        )

    return weekly_plan


def generate_learning_path_for_student(
    *,
    db_session: Session,
    student_profile: Any,
    role_override: str | None = None,
    weeks: int = 6,
) -> dict[str, Any]:
    if weeks < 1:
        raise ValueError("weeks must be at least 1.")

    skill_gap = analyze_skill_gap_for_student(
        db_session=db_session,
        student_profile=student_profile,
        role_override=role_override,
    )

    missing_skills = list(skill_gap.get("missing_skills", []))
    weekly_plan = _build_weekly_plan(missing_skills, weeks)

    return {
        "target_role": skill_gap["target_role"],
        "resolution_mode": skill_gap["resolution_mode"],
        "readiness_score": skill_gap["readiness_score"],
        "current_skills": skill_gap["current_skills"],
        "missing_skills": missing_skills,
        "weeks_requested": weeks,
        "weeks_planned": len(weekly_plan),
        "weekly_plan": weekly_plan,
    }
