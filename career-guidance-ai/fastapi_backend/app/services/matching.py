from __future__ import annotations

from collections.abc import Iterable


def parse_skills(values: Iterable[str | None]) -> set[str]:
    merged: set[str] = set()
    for value in values:
        if not value:
            continue
        tokens = [token.strip().lower() for token in value.replace(";", ",").split(",")]
        merged.update(token for token in tokens if token)
    return merged


def compute_match_score(student_skills: set[str], required_skills: set[str]) -> float:
    if not required_skills:
        return 0.0
    matched = len(student_skills.intersection(required_skills))
    return round(matched / len(required_skills), 2)

