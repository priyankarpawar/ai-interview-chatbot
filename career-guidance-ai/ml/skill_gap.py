from __future__ import annotations

import re
from typing import Any, Iterable, Sequence

from sqlalchemy.orm import Session

from models.job_model import Job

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

PROFICIENCY_SCORE = {
    "beginner": 1,
    "intermediate": 2,
    "advanced": 3,
}

PROFICIENCY_ALIASES = {
    "basic": "beginner",
    "novice": "beginner",
    "junior": "beginner",
    "mid": "intermediate",
    "expert": "advanced",
    "senior": "advanced",
    "pro": "advanced",
}


def _normalize_whitespace(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def normalize_text(value: str) -> str:
    return _normalize_whitespace(value).lower()


def _normalize_skill_name(value: str) -> str:
    canonical = normalize_text(value).replace(".", "").replace("_", " ")
    canonical = _normalize_whitespace(canonical.strip(":- "))
    return SKILL_ALIASES.get(canonical, canonical)


def _normalize_proficiency(value: str | None) -> str:
    normalized = normalize_text(value or "")
    normalized = PROFICIENCY_ALIASES.get(normalized, normalized)
    return normalized if normalized in PROFICIENCY_SCORE else "beginner"


def _split_skill_and_proficiency(part: str) -> tuple[str, str]:
    raw = _normalize_whitespace(part)
    if not raw:
        return "", "beginner"

    bracket_match = re.match(r"^(.*?)\s*[\(\[\{]\s*([a-zA-Z ]+)\s*[\)\]\}]$", raw)
    if bracket_match:
        skill_name = _normalize_skill_name(bracket_match.group(1))
        proficiency = _normalize_proficiency(bracket_match.group(2))
        return skill_name, proficiency

    separator_match = re.match(
        r"^(.*?)\s*[:|]\s*(beginner|basic|novice|junior|intermediate|mid|advanced|expert|senior|pro)\s*$",
        raw,
        flags=re.IGNORECASE,
    )
    if separator_match:
        skill_name = _normalize_skill_name(separator_match.group(1))
        proficiency = _normalize_proficiency(separator_match.group(2))
        return skill_name, proficiency

    return _normalize_skill_name(raw), "beginner"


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
        canonical, _proficiency = _split_skill_and_proficiency(part)
        if not canonical or canonical in seen:
            continue
        seen.add(canonical)
        skills.append(canonical)

    skills.sort()
    return skills


def parse_skill_proficiency(raw_skills: str | None) -> dict[str, str]:
    if raw_skills is None:
        return {}

    normalized_separators = re.sub(r"[|;/]+", ",", str(raw_skills))
    parts = [part.strip() for part in normalized_separators.split(",")]

    skill_levels: dict[str, str] = {}
    for part in parts:
        skill_name, proficiency = _split_skill_and_proficiency(part)
        if not skill_name:
            continue

        previous = skill_levels.get(skill_name)
        if previous is None or PROFICIENCY_SCORE[proficiency] > PROFICIENCY_SCORE[previous]:
            skill_levels[skill_name] = proficiency

    return dict(sorted(skill_levels.items()))


def tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", normalize_text(text)))


def _jaccard_similarity(left: set[str], right: set[str]) -> float:
    union = left.union(right)
    if not union:
        return 0.0
    intersection = left.intersection(right)
    return len(intersection) / len(union)


def _canonical_title(title: str) -> str:
    return normalize_text(title)


def _format_title(title: str) -> str:
    return _normalize_whitespace(title).title()


def _group_jobs_by_title(jobs: Sequence[Job]) -> dict[str, list[Job]]:
    grouped: dict[str, list[Job]] = {}
    for job in jobs:
        key = _canonical_title(job.job_title)
        if not key:
            continue
        grouped.setdefault(key, []).append(job)
    return grouped


def aggregate_required_skills(jobs: Sequence[Job]) -> list[str]:
    required: set[str] = set()
    for job in jobs:
        required.update(parse_skill_text(job.required_skills))
    return sorted(required)


def resolve_target_role(jobs: Sequence[Job], requested_role: str) -> dict[str, Any]:
    role_input = _normalize_whitespace(requested_role)
    if not role_input:
        raise ValueError("Target role is required.")

    grouped = _group_jobs_by_title(jobs)
    if not grouped:
        raise ValueError("No jobs available for role resolution.")

    query_key = _canonical_title(role_input)
    if query_key in grouped:
        matched = grouped[query_key]
        return {
            "target_role": _format_title(matched[0].job_title),
            "resolution_mode": "exact",
            "matched_jobs": matched,
        }

    query_tokens = tokenize(role_input)
    ranked_candidates: list[tuple[float, int, str]] = []
    for key, role_jobs in grouped.items():
        similarity = _jaccard_similarity(query_tokens, tokenize(key))
        ranked_candidates.append((similarity, len(role_jobs), key))

    ranked_candidates.sort(key=lambda item: (-item[0], -item[1], item[2]))
    best_similarity, _count, best_key = ranked_candidates[0]
    if best_similarity <= 0:
        raise ValueError(f"Target role '{requested_role}' not found in available jobs.")

    matched = grouped[best_key]
    return {
        "target_role": _format_title(matched[0].job_title),
        "resolution_mode": "fuzzy",
        "matched_jobs": matched,
    }


def analyze_skill_gap_from_jobs(
    student_skills: Iterable[str] | str | None,
    requested_role: str,
    jobs: Sequence[Job],
) -> dict[str, Any]:
    if isinstance(student_skills, str) or student_skills is None:
        current_skills = parse_skill_text(student_skills)
        current_skill_levels = parse_skill_proficiency(student_skills)
    else:
        serialized = ", ".join(student_skills)
        current_skills = parse_skill_text(serialized)
        current_skill_levels = parse_skill_proficiency(serialized)

    role_resolution = resolve_target_role(jobs, requested_role)
    required_skills = aggregate_required_skills(role_resolution["matched_jobs"])

    current_skill_set = set(current_skills)
    matched_skills = sorted(skill for skill in required_skills if skill in current_skill_set)
    missing_skills = sorted(skill for skill in required_skills if skill not in current_skill_set)

    readiness_score = 0.0
    if required_skills:
        readiness_score = round(len(matched_skills) / len(required_skills), 2)

    matched_skills_detailed = []
    matched_proficiency_sum = 0
    strong_skills: list[str] = []
    moderate_skills: list[str] = []
    beginner_skills: list[str] = []

    for skill in matched_skills:
        proficiency = current_skill_levels.get(skill, "beginner")
        proficiency_score = PROFICIENCY_SCORE[proficiency]
        matched_proficiency_sum += proficiency_score

        if proficiency_score >= 3:
            strong_skills.append(skill)
        elif proficiency_score == 2:
            moderate_skills.append(skill)
        else:
            beginner_skills.append(skill)

        matched_skills_detailed.append(
            {
                "skill": skill,
                "proficiency_level": proficiency,
                "proficiency_score": proficiency_score,
            }
        )

    missing_skills_detailed = [
        {"skill": skill, "required_level": "beginner"}
        for skill in missing_skills
    ]

    proficiency_weighted_readiness = 0.0
    if required_skills:
        proficiency_weighted_readiness = round(
            matched_proficiency_sum / (len(required_skills) * 3),
            2,
        )

    average_matched_proficiency = 0.0
    if matched_skills:
        average_matched_proficiency = round(matched_proficiency_sum / len(matched_skills), 2)

    return {
        "target_role": role_resolution["target_role"],
        "resolution_mode": role_resolution["resolution_mode"],
        "current_skills": current_skills,
        "current_skill_proficiency": current_skill_levels,
        "required_skills": required_skills,
        "matched_skills": matched_skills,
        "matched_skills_detailed": matched_skills_detailed,
        "missing_skills": missing_skills,
        "missing_skills_detailed": missing_skills_detailed,
        "readiness_score": readiness_score,
        "proficiency_weighted_readiness": proficiency_weighted_readiness,
        "proficiency_summary": {
            "average_matched_proficiency": average_matched_proficiency,
            "strong_skills": strong_skills,
            "moderate_skills": moderate_skills,
            "beginner_skills": beginner_skills,
        },
    }


def analyze_skill_gap_for_student(
    db_session: Session,
    student_profile: Any,
    role_override: str | None = None,
) -> dict[str, Any]:
    if student_profile is None:
        raise ValueError("Complete profile first.")

    if not student_profile.skills:
        raise ValueError("Please add your skills in profile before running skill gap analysis.")

    requested_role = _normalize_whitespace(role_override or student_profile.preferred_role or "")
    if not requested_role:
        raise ValueError("Preferred role is required in profile.")

    jobs = db_session.query(Job).all()
    if not jobs:
        raise ValueError("No job records found. Add jobs first.")

    return analyze_skill_gap_from_jobs(student_profile.skills, requested_role, jobs)
