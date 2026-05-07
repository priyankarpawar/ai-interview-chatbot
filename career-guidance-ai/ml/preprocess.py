from __future__ import annotations

import re
from decimal import Decimal
from typing import Any

import pandas as pd
from sqlalchemy.orm import Session

from models.job_model import Job

# Canonical names for common variants so skills are comparable across data sources.
SKILL_ALIASES = {
    "python3": "python",
    "py": "python",
    "sql server": "sql",
    "mysql": "sql",
    "postgresql": "sql",
    "postgre sql": "sql",
    "powerbi": "power bi",
    "ms power bi": "power bi",
    "machine-learning": "machine learning",
    "ml": "machine learning",
    "data viz": "data visualization",
    "dataviz": "data visualization",
}

EXPERIENCE_ALIASES = {
    "fresher": "beginner",
    "entry": "beginner",
    "entry-level": "beginner",
    "junior": "beginner",
    "mid": "intermediate",
    "mid-level": "intermediate",
    "senior": "advanced",
    "expert": "advanced",
}


def _normalize_whitespace(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def normalize_job_title(title: str) -> str:
    cleaned = _normalize_whitespace(title)
    return cleaned.title()


def normalize_skill_name(skill: str) -> str:
    cleaned = _normalize_whitespace(skill.lower())
    cleaned = cleaned.replace(".", "").replace("_", " ")
    return SKILL_ALIASES.get(cleaned, cleaned)


def parse_skill_text(raw_skills: str | None) -> list[str]:
    if raw_skills is None:
        return []

    normalized_separators = re.sub(r"[|;/]+", ",", str(raw_skills))
    parts = [part.strip() for part in normalized_separators.split(",")]

    seen: set[str] = set()
    skills: list[str] = []
    for part in parts:
        if not part:
            continue
        canonical = normalize_skill_name(part)
        if not canonical or canonical in seen:
            continue
        seen.add(canonical)
        skills.append(canonical)

    skills.sort()
    return skills


def normalize_experience_level(value: str | None) -> str:
    if not value:
        return "beginner"

    cleaned = _normalize_whitespace(str(value).lower())
    cleaned = EXPERIENCE_ALIASES.get(cleaned, cleaned)

    if cleaned in {"beginner", "intermediate", "advanced"}:
        return cleaned
    return "beginner"


def _to_decimal(value: Any) -> Decimal:
    if pd.isna(value):
        return Decimal("0")
    try:
        return Decimal(str(value))
    except Exception:
        return Decimal("0")


def preprocess_jobs_dataframe(job_df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Clean and normalize job records using pandas."""
    if job_df.empty:
        return job_df.copy(), {"total_rows": 0, "empty_title_rows": 0, "duplicate_rows": 0}

    df = job_df.copy()

    expected_columns = ["id", "job_title", "required_skills", "min_salary", "max_salary", "experience_level"]
    for column in expected_columns:
        if column not in df.columns:
            df[column] = None

    df["job_title"] = df["job_title"].fillna("").astype(str).map(_normalize_whitespace)
    empty_title_rows = int((df["job_title"] == "").sum())
    df = df[df["job_title"] != ""].copy()
    df["job_title"] = df["job_title"].map(normalize_job_title)

    df["required_skill_tokens"] = df["required_skills"].map(parse_skill_text)
    df["required_skills"] = df["required_skill_tokens"].map(lambda values: ", ".join(values))
    df["skills_vector"] = df["required_skill_tokens"].map(lambda values: "|".join(values))

    df["experience_level"] = df["experience_level"].map(normalize_experience_level)

    df["min_salary"] = pd.to_numeric(df["min_salary"], errors="coerce").fillna(0)
    df["max_salary"] = pd.to_numeric(df["max_salary"], errors="coerce").fillna(df["min_salary"])

    swap_mask = df["min_salary"] > df["max_salary"]
    if swap_mask.any():
        min_values = df.loc[swap_mask, "min_salary"].copy()
        df.loc[swap_mask, "min_salary"] = df.loc[swap_mask, "max_salary"]
        df.loc[swap_mask, "max_salary"] = min_values

    duplicate_mask = df.duplicated(subset=["job_title", "required_skills", "experience_level"], keep="first")
    duplicate_rows = int(duplicate_mask.sum())
    df["is_duplicate"] = duplicate_mask

    metrics = {
        "total_rows": int(len(job_df)),
        "empty_title_rows": empty_title_rows,
        "duplicate_rows": duplicate_rows,
    }
    return df, metrics


def preprocess_jobs_from_database(db_session: Session, apply_changes: bool = False) -> dict[str, Any]:
    """
    Module 4 runner:
    - fetch jobs from MySQL
    - clean/normalize using pandas
    - optionally write cleaned values back to DB
    """
    jobs = db_session.query(Job).order_by(Job.id.asc()).all()
    if not jobs:
        return {
            "status": "ok",
            "message": "No job records found.",
            "apply_changes": apply_changes,
            "metrics": {"total_rows": 0, "empty_title_rows": 0, "duplicate_rows": 0, "updated_rows": 0},
            "preview": [],
        }

    raw_records = [
        {
            "id": job.id,
            "job_title": job.job_title,
            "required_skills": job.required_skills,
            "min_salary": float(job.min_salary),
            "max_salary": float(job.max_salary),
            "experience_level": job.experience_level,
        }
        for job in jobs
    ]

    raw_df = pd.DataFrame(raw_records)
    cleaned_df, metrics = preprocess_jobs_dataframe(raw_df)

    updated_rows = 0
    if apply_changes:
        rows_by_id = {int(row["id"]): row for _, row in cleaned_df.iterrows()}
        for job in jobs:
            row = rows_by_id.get(job.id)
            if row is None:
                continue

            new_title = row["job_title"]
            new_skills = row["required_skills"]
            new_experience = row["experience_level"]
            new_min = _to_decimal(row["min_salary"])
            new_max = _to_decimal(row["max_salary"])

            changed = False
            if job.job_title != new_title:
                job.job_title = new_title
                changed = True
            if job.required_skills != new_skills:
                job.required_skills = new_skills
                changed = True
            if job.experience_level != new_experience:
                job.experience_level = new_experience
                changed = True
            if job.min_salary != new_min:
                job.min_salary = new_min
                changed = True
            if job.max_salary != new_max:
                job.max_salary = new_max
                changed = True

            if changed:
                updated_rows += 1

        db_session.commit()

    preview_columns = ["id", "job_title", "required_skills", "skills_vector", "experience_level", "is_duplicate"]
    preview = cleaned_df[preview_columns].head(20).to_dict(orient="records")

    metrics["updated_rows"] = updated_rows
    return {
        "status": "ok",
        "apply_changes": apply_changes,
        "metrics": metrics,
        "preview": preview,
    }

