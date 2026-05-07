from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

from sqlalchemy import bindparam, text
from sqlalchemy.orm import Session


def _normalize_skill(skill: str) -> str:
    return skill.strip().lower()


def _dedupe_keep_order(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for value in values:
        normalized = _normalize_skill(value)
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        ordered.append(normalized)
    return ordered


def parse_student_skills(student_skills: Sequence[str] | str) -> list[str]:
    """
    Normalize student skill input.
    Supports either:
    - list/tuple of skills
    - comma-separated string
    """
    if isinstance(student_skills, str):
        tokens = [token for token in student_skills.replace(";", ",").split(",")]
        return _dedupe_keep_order(tokens)
    return _dedupe_keep_order(student_skills)


def fetch_required_skills_for_role(db: Session, target_job_role: str) -> list[str]:
    """
    Step 1: Fetch required skills from DB for a target role.
    """
    query = text(
        """
        SELECT s.skill_name
        FROM job_roles jr
        JOIN role_skills rs ON rs.role_id = jr.id
        JOIN skills s ON s.id = rs.skill_id
        WHERE LOWER(jr.role_name) = LOWER(:target_job_role)
        ORDER BY
            CASE rs.importance_level
                WHEN 'critical' THEN 1
                WHEN 'high' THEN 2
                WHEN 'medium' THEN 3
                ELSE 4
            END,
            s.skill_name
        """
    )
    rows = db.execute(query, {"target_job_role": target_job_role}).fetchall()
    return [row[0] for row in rows]


def identify_missing_skills(student_skills: Sequence[str], required_skills: Sequence[str]) -> list[str]:
    """
    Step 2 + 3: Compare and return missing skills.
    """
    student_set = {_normalize_skill(skill) for skill in student_skills if skill}
    missing: list[str] = []
    for required in required_skills:
        if _normalize_skill(required) not in student_set:
            missing.append(required)
    return missing


def fetch_recommended_courses_for_skills(
    db: Session,
    missing_skills: Sequence[str],
    max_courses: int = 12,
) -> list[dict[str, Any]]:
    """
    Step 4: Suggest courses based on missing skills.
    """
    normalized_missing = _dedupe_keep_order(missing_skills)
    if not normalized_missing:
        return []

    query = (
        text(
            """
            SELECT
                s.skill_name,
                c.course_name,
                c.platform,
                c.course_link,
                c.duration
            FROM courses c
            JOIN skills s ON s.id = c.skill_id
            WHERE LOWER(s.skill_name) IN :missing_skills
            ORDER BY s.skill_name, c.course_name
            LIMIT :max_courses
            """
        )
        .bindparams(bindparam("missing_skills", expanding=True))
    )

    rows = db.execute(
        query,
        {"missing_skills": normalized_missing, "max_courses": max_courses},
    ).fetchall()

    return [
        {
            "skill_name": row[0],
            "course_name": row[1],
            "platform": row[2],
            "course_link": row[3],
            "duration": row[4],
        }
        for row in rows
    ]


def analyze_skill_gap(db: Session, student_skills: Sequence[str] | str, target_job_role: str) -> dict[str, Any]:
    """
    Main function requested:
    Input:
      - student skills
      - target job role
    Output:
      - missing_skills
      - recommended_courses
    """
    normalized_student_skills = parse_student_skills(student_skills)
    required_skills = fetch_required_skills_for_role(db, target_job_role)

    if not required_skills:
        return {
            "missing_skills": [],
            "recommended_courses": [],
            "message": f"No required skills found for role '{target_job_role}'.",
        }

    missing_skills = identify_missing_skills(normalized_student_skills, required_skills)
    recommended_courses = fetch_recommended_courses_for_skills(db, missing_skills)

    return {
        "missing_skills": missing_skills,
        "recommended_courses": recommended_courses,
    }

