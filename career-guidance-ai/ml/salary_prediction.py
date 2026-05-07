from __future__ import annotations

import statistics
from decimal import Decimal
from typing import Any, Sequence

from sqlalchemy.orm import Session

from models.job_model import Job
from ml.skill_gap import aggregate_required_skills, parse_skill_text, resolve_target_role, tokenize

EXPERIENCE_RANK = {
    "beginner": 0,
    "intermediate": 1,
    "advanced": 2,
}

MIN_REGRESSION_ROWS = 5


def _normalize_experience(value: str | None) -> str:
    normalized = (value or "beginner").strip().lower()
    if normalized not in EXPERIENCE_RANK:
        return "beginner"
    return normalized


def _to_float(value: Decimal | float | int) -> float:
    return float(value)


def _job_feature_value(job: Job) -> float:
    required_skill_count = float(len(parse_skill_text(job.required_skills)))
    experience_rank = float(EXPERIENCE_RANK[_normalize_experience(job.experience_level)])
    title_token_count = float(len(tokenize(job.job_title)))
    return required_skill_count + (experience_rank * 0.8) + (title_token_count * 0.2)


def _fit_linear_regression_1d(x_values: list[float], y_values: list[float]) -> tuple[float, float] | None:
    if len(x_values) < 2 or len(set(x_values)) <= 1:
        return None

    x_mean = statistics.mean(x_values)
    y_mean = statistics.mean(y_values)

    numerator = sum((x - x_mean) * (y - y_mean) for x, y in zip(x_values, y_values))
    denominator = sum((x - x_mean) ** 2 for x in x_values)
    if denominator == 0:
        return None

    slope = numerator / denominator
    intercept = y_mean - (slope * x_mean)
    return slope, intercept


def _predict_with_regression(jobs: Sequence[Job], prediction_feature: float) -> dict[str, float] | None:
    if len(jobs) < MIN_REGRESSION_ROWS:
        return None

    x_values: list[float] = []
    y_min: list[float] = []
    y_max: list[float] = []

    for job in jobs:
        x_values.append(_job_feature_value(job))
        y_min.append(_to_float(job.min_salary))
        y_max.append(_to_float(job.max_salary))

    if len(set(y_min)) <= 1 or len(set(y_max)) <= 1:
        return None

    min_model = _fit_linear_regression_1d(x_values, y_min)
    max_model = _fit_linear_regression_1d(x_values, y_max)
    if min_model is None or max_model is None:
        return None

    min_slope, min_intercept = min_model
    max_slope, max_intercept = max_model

    predicted_min = max(0.0, (min_slope * prediction_feature) + min_intercept)
    predicted_max = max(0.0, (max_slope * prediction_feature) + max_intercept)

    if predicted_max < predicted_min:
        predicted_min, predicted_max = predicted_max, predicted_min

    min_residuals = [abs(actual - ((min_slope * x) + min_intercept)) for x, actual in zip(x_values, y_min)]
    max_residuals = [abs(actual - ((max_slope * x) + max_intercept)) for x, actual in zip(x_values, y_max)]

    min_mae = statistics.mean(min_residuals) if min_residuals else 0.0
    max_mae = statistics.mean(max_residuals) if max_residuals else 0.0

    return {
        "predicted_min": predicted_min,
        "predicted_max": predicted_max,
        "min_mae": min_mae,
        "max_mae": max_mae,
        "min_slope": min_slope,
        "max_slope": max_slope,
    }


def _median_salary_from_jobs(jobs: Sequence[Job]) -> tuple[float, float] | None:
    if not jobs:
        return None

    min_values = sorted(_to_float(job.min_salary) for job in jobs)
    max_values = sorted(_to_float(job.max_salary) for job in jobs)
    return statistics.median(min_values), statistics.median(max_values)


def _clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def _confidence_label(score: float) -> str:
    if score >= 0.75:
        return "high"
    if score >= 0.55:
        return "medium"
    return "low"


def _feature_influence(required_skill_count: float, experience_component: float, role_component: float) -> list[dict[str, float | str]]:
    raw = {
        "required_skill_load": required_skill_count,
        "experience_signal": experience_component,
        "role_specificity_signal": role_component,
    }
    total = sum(abs(value) for value in raw.values()) or 1.0

    rows = [
        {
            "feature": feature,
            "value": round(value, 2),
            "share": round(abs(value) / total, 2),
        }
        for feature, value in raw.items()
    ]
    rows.sort(key=lambda item: (-float(item["share"]), str(item["feature"])))
    return rows


def predict_salary_from_jobs(
    student_skills: str | None,
    student_experience_level: str | None,
    preferred_role: str | None,
    jobs: Sequence[Job],
) -> dict[str, Any]:
    if not jobs:
        raise ValueError("No job records available for salary prediction.")

    student_skill_list = parse_skill_text(student_skills)
    student_experience = _normalize_experience(student_experience_level)

    resolved_role_title: str | None = None
    resolution_mode: str | None = None
    role_jobs: list[Job] = []

    if preferred_role and preferred_role.strip():
        try:
            resolved = resolve_target_role(jobs, preferred_role)
            resolved_role_title = resolved["target_role"]
            resolution_mode = resolved["resolution_mode"]
            role_jobs = list(resolved["matched_jobs"])
        except ValueError:
            resolved_role_title = None
            resolution_mode = "unresolved"
            role_jobs = []

    required_skill_count = 0.0
    title_token_count = 1.0

    if role_jobs:
        required_skill_count = float(len(aggregate_required_skills(role_jobs)))
        title_token_count = float(len(tokenize(resolved_role_title or preferred_role or "role")) or 1)
    else:
        avg_required = statistics.mean(len(parse_skill_text(job.required_skills)) for job in jobs)
        required_skill_count = float(avg_required)
        title_token_count = float(len(tokenize(preferred_role or "role")) or 1)

    experience_component = float(EXPERIENCE_RANK[student_experience]) * 0.8
    role_component = title_token_count * 0.2
    prediction_feature = required_skill_count + experience_component + role_component

    regression_prediction = _predict_with_regression(jobs, prediction_feature)

    source = ""
    regression_details: dict[str, float] | None = None
    if regression_prediction is not None:
        predicted_min = regression_prediction["predicted_min"]
        predicted_max = regression_prediction["predicted_max"]
        regression_details = regression_prediction
        source = "regression"
    else:
        role_median = _median_salary_from_jobs(role_jobs)
        if role_median is not None:
            predicted_min, predicted_max = role_median
            source = "fallback_role_median"
        else:
            global_median = _median_salary_from_jobs(jobs)
            if global_median is None:
                raise ValueError("Insufficient data to predict salary.")
            predicted_min, predicted_max = global_median
            source = "fallback_global_median"

    predicted_min = round(max(0.0, predicted_min), 2)
    predicted_max = round(max(predicted_min, predicted_max), 2)
    predicted_mid = round((predicted_min + predicted_max) / 2.0, 2)

    confidence_score = 0.0
    uncertainty_ratio = 0.25

    if source == "regression" and regression_details is not None:
        mae = max(regression_details["min_mae"], regression_details["max_mae"])
        salary_span = max(predicted_max - predicted_min, 1.0)
        error_ratio = _clamp(mae / salary_span, 0.0, 1.0)
        data_factor = _clamp(len(jobs) / 25.0, 0.0, 1.0)
        confidence_score = _clamp(0.55 + (0.3 * data_factor) - (0.25 * error_ratio), 0.2, 0.95)
        uncertainty_ratio = _clamp(0.08 + (0.18 * error_ratio), 0.08, 0.22)
    elif source == "fallback_role_median":
        role_factor = _clamp(len(role_jobs) / 15.0, 0.0, 1.0)
        confidence_score = _clamp(0.52 + (0.18 * role_factor), 0.2, 0.95)
        uncertainty_ratio = 0.2
    else:
        global_factor = _clamp(len(jobs) / 25.0, 0.0, 1.0)
        confidence_score = _clamp(0.4 + (0.12 * global_factor), 0.2, 0.95)
        uncertainty_ratio = 0.28

    lower_mid = round(max(0.0, predicted_mid * (1 - uncertainty_ratio)), 2)
    upper_mid = round(max(lower_mid, predicted_mid * (1 + uncertainty_ratio)), 2)

    return {
        "target_role": resolved_role_title,
        "resolution_mode": resolution_mode,
        "source": source,
        "predicted_min": predicted_min,
        "predicted_max": predicted_max,
        "predicted_mid": predicted_mid,
        "confidence_score": round(confidence_score, 2),
        "confidence_label": _confidence_label(confidence_score),
        "confidence_band": {
            "uncertainty_ratio": round(uncertainty_ratio, 2),
            "lower_mid": lower_mid,
            "upper_mid": upper_mid,
        },
        "feature_influence": _feature_influence(required_skill_count, experience_component, role_component),
        "context": {
            "student_skill_count": len(student_skill_list),
            "required_skill_count": int(round(required_skill_count)),
            "experience_level": student_experience,
            "training_rows": len(jobs),
            "role_job_count": len(role_jobs),
        },
    }


def predict_salary_for_student(
    db_session: Session,
    student_profile: Any,
) -> dict[str, Any]:
    if student_profile is None:
        raise ValueError("Complete profile first.")

    if not student_profile.skills:
        raise ValueError("Please add your skills in profile before salary prediction.")

    if not student_profile.preferred_role:
        raise ValueError("Preferred role is required in profile.")

    jobs = db_session.query(Job).all()
    return predict_salary_from_jobs(
        student_skills=student_profile.skills,
        student_experience_level=student_profile.experience_level,
        preferred_role=student_profile.preferred_role,
        jobs=jobs,
    )
