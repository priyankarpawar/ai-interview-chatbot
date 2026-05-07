import hashlib
import json
from datetime import datetime

from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from extensions import db
from models.application_model import JobApplication
from models.interview_attempt_model import InterviewPrepAttempt
from models.learning_progress_model import LearningPathProgress
from models.student_model import StudentProfile
from routes import role_required

ai_bp = Blueprint("ai", __name__, url_prefix="/ai")


def _get_current_student_profile() -> StudentProfile | None:
    return StudentProfile.query.filter_by(user_id=current_user.id).first()


def _activity_hash(target_role: str, week_number: int, skill: str, activity_text: str) -> str:
    raw = f"{target_role.strip().lower()}|{week_number}|{skill.strip().lower()}|{activity_text.strip().lower()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _normalize_weak_skills(raw_value) -> list[str]:
    if raw_value is None:
        return []
    if isinstance(raw_value, list):
        return [str(item).strip() for item in raw_value if str(item).strip()]

    text = str(raw_value)
    parts = [chunk.strip() for chunk in text.replace("|", ",").split(",")]
    return [chunk for chunk in parts if chunk]


def _sync_learning_progress_entries(user_id: int, target_role: str, weekly_plan: list[dict]) -> dict[str, float | int]:
    total_activities = 0
    completed_activities = 0

    for week_entry in weekly_plan:
        week_number = int(week_entry.get("week") or 0)
        for activity_group in week_entry.get("activities", []):
            skill = str(activity_group.get("skill") or "").strip().lower()
            activity_texts = [
                str(item).strip()
                for item in activity_group.get("activities", [])
                if str(item).strip()
            ]

            activity_items = []
            for activity_text in activity_texts:
                total_activities += 1
                activity_hash = _activity_hash(target_role, week_number, skill, activity_text)

                entry = LearningPathProgress.query.filter_by(
                    user_id=user_id,
                    target_role=target_role,
                    week_number=week_number,
                    skill=skill,
                    activity_hash=activity_hash,
                ).first()

                if entry is None:
                    entry = LearningPathProgress(
                        user_id=user_id,
                        target_role=target_role,
                        week_number=week_number,
                        skill=skill,
                        activity_text=activity_text,
                        activity_hash=activity_hash,
                        is_completed=False,
                    )
                    db.session.add(entry)
                    db.session.flush()

                if entry.is_completed:
                    completed_activities += 1

                activity_items.append(
                    {
                        "activity_hash": activity_hash,
                        "activity_text": entry.activity_text,
                        "is_completed": bool(entry.is_completed),
                        "completed_at": entry.completed_at.isoformat() if entry.completed_at else None,
                    }
                )

            activity_group["activity_items"] = activity_items

    db.session.commit()

    completion_rate = 0.0
    if total_activities > 0:
        completion_rate = round(completed_activities / total_activities, 2)

    return {
        "total_activities": total_activities,
        "completed_activities": completed_activities,
        "completion_rate": completion_rate,
    }


def _learning_progress_summary(user_id: int, target_role: str | None = None) -> dict[str, float | int]:
    query = LearningPathProgress.query.filter_by(user_id=user_id)
    if target_role:
        query = query.filter_by(target_role=target_role)

    total_activities = query.count()
    completed_activities = query.filter(LearningPathProgress.is_completed.is_(True)).count()
    completion_rate = round(completed_activities / total_activities, 2) if total_activities else 0.0

    return {
        "total_activities": total_activities,
        "completed_activities": completed_activities,
        "completion_rate": completion_rate,
    }


def _parse_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


@ai_bp.route("/status")
@login_required
def ai_status():
    return jsonify(
        {
            "message": "Modules 4-9 are available.",
            "status": "module_9_ready",
        }
    )


@ai_bp.route("/preprocess/jobs", methods=["GET"])
@login_required
@role_required("admin")
def preprocess_jobs():
    """
    Module 4 endpoint:
    - /ai/preprocess/jobs?apply=0 (preview only)
    - /ai/preprocess/jobs?apply=1 (preview + write cleaned values to DB)
    """
    apply_changes = request.args.get("apply", "0").strip() == "1"

    try:
        from ml.preprocess import preprocess_jobs_from_database
    except ModuleNotFoundError as exc:
        return (
            jsonify(
                {
                    "status": "error",
                    "message": (
                        "Missing dependency for preprocessing: "
                        f"{exc.name}. Install requirements with 'pip install -r requirements.txt'."
                    ),
                }
            ),
            500,
        )

    result = preprocess_jobs_from_database(db.session, apply_changes=apply_changes)
    return jsonify(result)


@ai_bp.route("/skill-gap", methods=["GET"])
@login_required
@role_required("student")
def skill_gap():
    student_profile = _get_current_student_profile()
    role_override = request.args.get("role", "").strip() or None

    from ml.skill_gap import analyze_skill_gap_for_student

    try:
        payload = analyze_skill_gap_for_student(
            db_session=db.session,
            student_profile=student_profile,
            role_override=role_override,
        )
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400

    return jsonify({"status": "ok", **payload})


@ai_bp.route("/recommend/jobs", methods=["GET"])
@login_required
@role_required("student")
def recommend_jobs():
    student_profile = _get_current_student_profile()
    raw_limit = request.args.get("limit", "10").strip()

    try:
        limit = int(raw_limit)
    except ValueError:
        return jsonify({"status": "error", "message": "limit must be an integer."}), 400

    from ml.recommendation import recommend_jobs_for_student

    try:
        payload = recommend_jobs_for_student(
            db_session=db.session,
            student_profile=student_profile,
            limit=limit,
        )
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400

    recommended_ids = [item["id"] for item in payload.get("recommendations", [])]
    applied_ids = {
        job_id
        for (job_id,) in (
            db.session.query(JobApplication.job_id)
            .filter(
                JobApplication.student_id == current_user.id,
                JobApplication.job_id.in_(recommended_ids),
            )
            .all()
        )
    }

    for recommendation in payload.get("recommendations", []):
        recommendation["already_applied"] = recommendation["id"] in applied_ids

    return jsonify({"status": "ok", **payload})


@ai_bp.route("/salary-prediction", methods=["GET"])
@login_required
@role_required("student")
def salary_prediction():
    student_profile = _get_current_student_profile()

    from ml.salary_prediction import predict_salary_for_student

    try:
        payload = predict_salary_for_student(
            db_session=db.session,
            student_profile=student_profile,
        )
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400

    return jsonify({"status": "ok", **payload})


@ai_bp.route("/learning-path", methods=["GET"])
@login_required
@role_required("student")
def learning_path():
    student_profile = _get_current_student_profile()
    role_override = request.args.get("role", "").strip() or None
    raw_weeks = request.args.get("weeks", "6").strip()

    try:
        weeks = int(raw_weeks)
    except ValueError:
        return jsonify({"status": "error", "message": "weeks must be an integer."}), 400

    from ml.learning_path import generate_learning_path_for_student

    try:
        payload = generate_learning_path_for_student(
            db_session=db.session,
            student_profile=student_profile,
            role_override=role_override,
            weeks=weeks,
        )
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400

    progress_summary = _sync_learning_progress_entries(
        user_id=current_user.id,
        target_role=payload["target_role"],
        weekly_plan=payload.get("weekly_plan", []),
    )
    payload["progress_summary"] = progress_summary

    return jsonify({"status": "ok", **payload})


@ai_bp.route("/learning-path/progress", methods=["GET"])
@login_required
@role_required("student")
def learning_path_progress():
    target_role = request.args.get("role", "").strip() or None
    raw_limit = request.args.get("limit", "100").strip()

    try:
        limit = max(1, min(int(raw_limit), 500))
    except ValueError:
        return jsonify({"status": "error", "message": "limit must be an integer."}), 400

    query = LearningPathProgress.query.filter_by(user_id=current_user.id)
    if target_role:
        query = query.filter_by(target_role=target_role)

    rows = (
        query.order_by(
            LearningPathProgress.target_role.asc(),
            LearningPathProgress.week_number.asc(),
            LearningPathProgress.skill.asc(),
            LearningPathProgress.created_at.asc(),
        )
        .limit(limit)
        .all()
    )

    entries = [
        {
            "id": row.id,
            "target_role": row.target_role,
            "week_number": row.week_number,
            "skill": row.skill,
            "activity_text": row.activity_text,
            "activity_hash": row.activity_hash,
            "is_completed": bool(row.is_completed),
            "completed_at": row.completed_at.isoformat() if row.completed_at else None,
        }
        for row in rows
    ]

    summary = _learning_progress_summary(current_user.id, target_role)
    return jsonify({"status": "ok", "entries": entries, "summary": summary})


@ai_bp.route("/learning-path/progress", methods=["POST"])
@login_required
@role_required("student")
def learning_path_progress_update():
    payload = request.get_json(silent=True) or request.form

    target_role = str(payload.get("target_role", "")).strip()
    skill = str(payload.get("skill", "")).strip().lower()
    activity_hash = str(payload.get("activity_hash", "")).strip().lower()
    activity_text = str(payload.get("activity_text", "")).strip()

    week_raw = payload.get("week_number", payload.get("week"))
    try:
        week_number = int(week_raw)
    except (TypeError, ValueError):
        return jsonify({"status": "error", "message": "week_number must be an integer."}), 400

    if not target_role or not skill:
        return jsonify({"status": "error", "message": "target_role and skill are required."}), 400

    if not activity_hash:
        if not activity_text:
            return jsonify({"status": "error", "message": "activity_hash or activity_text is required."}), 400
        activity_hash = _activity_hash(target_role, week_number, skill, activity_text)

    entry = LearningPathProgress.query.filter_by(
        user_id=current_user.id,
        target_role=target_role,
        week_number=week_number,
        skill=skill,
        activity_hash=activity_hash,
    ).first()

    if entry is None:
        if not activity_text:
            return jsonify({"status": "error", "message": "Progress item not found."}), 404
        entry = LearningPathProgress(
            user_id=current_user.id,
            target_role=target_role,
            week_number=week_number,
            skill=skill,
            activity_text=activity_text,
            activity_hash=activity_hash,
            is_completed=False,
        )
        db.session.add(entry)

    is_completed = _parse_bool(payload.get("is_completed"))
    entry.is_completed = is_completed
    entry.completed_at = datetime.utcnow() if is_completed else None
    db.session.commit()

    summary = _learning_progress_summary(current_user.id, target_role)

    return jsonify(
        {
            "status": "ok",
            "message": "Progress updated.",
            "entry": {
                "id": entry.id,
                "target_role": entry.target_role,
                "week_number": entry.week_number,
                "skill": entry.skill,
                "activity_text": entry.activity_text,
                "activity_hash": entry.activity_hash,
                "is_completed": bool(entry.is_completed),
                "completed_at": entry.completed_at.isoformat() if entry.completed_at else None,
            },
            "summary": summary,
        }
    )


@ai_bp.route("/interview-prep", methods=["GET"])
@login_required
@role_required("student")
def interview_prep():
    student_profile = _get_current_student_profile()
    role_override = request.args.get("role", "").strip() or None
    raw_limit = request.args.get("limit", "12").strip()

    try:
        limit = int(raw_limit)
    except ValueError:
        return jsonify({"status": "error", "message": "limit must be an integer."}), 400

    from ml.interview_prep import generate_interview_prep_for_student

    try:
        payload = generate_interview_prep_for_student(
            db_session=db.session,
            student_profile=student_profile,
            role_override=role_override,
            limit=limit,
        )
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400

    latest_attempt = (
        InterviewPrepAttempt.query.filter_by(user_id=current_user.id)
        .order_by(InterviewPrepAttempt.created_at.desc(), InterviewPrepAttempt.id.desc())
        .first()
    )
    if latest_attempt is not None:
        payload["latest_attempt"] = {
            "id": latest_attempt.id,
            "target_role": latest_attempt.target_role,
            "score_percent": float(latest_attempt.score_percent),
            "created_at": latest_attempt.created_at.isoformat() if latest_attempt.created_at else None,
        }

    return jsonify({"status": "ok", **payload})


@ai_bp.route("/interview-prep/attempt", methods=["POST"])
@login_required
@role_required("student")
def interview_prep_attempt_create():
    payload = request.get_json(silent=True) or request.form

    target_role = str(payload.get("target_role", "")).strip()
    weak_skills = _normalize_weak_skills(payload.get("weak_skills"))

    try:
        total_questions = int(payload.get("total_questions", 0))
        correct_answers = int(payload.get("correct_answers", 0))
    except (TypeError, ValueError):
        return jsonify({"status": "error", "message": "total_questions and correct_answers must be integers."}), 400

    if total_questions < 1:
        return jsonify({"status": "error", "message": "total_questions must be at least 1."}), 400

    if correct_answers < 0 or correct_answers > total_questions:
        return jsonify({"status": "error", "message": "correct_answers must be between 0 and total_questions."}), 400

    if not target_role:
        profile = _get_current_student_profile()
        target_role = (getattr(profile, "preferred_role", "") or "general").strip() or "general"

    score_percent = round((correct_answers / total_questions) * 100, 2)

    attempt = InterviewPrepAttempt(
        user_id=current_user.id,
        target_role=target_role,
        total_questions=total_questions,
        correct_answers=correct_answers,
        score_percent=score_percent,
        weak_skills_json=json.dumps(weak_skills, ensure_ascii=True),
    )
    db.session.add(attempt)
    db.session.commit()

    return jsonify(
        {
            "status": "ok",
            "message": "Interview attempt saved.",
            "attempt": {
                "id": attempt.id,
                "target_role": attempt.target_role,
                "total_questions": attempt.total_questions,
                "correct_answers": attempt.correct_answers,
                "score_percent": float(attempt.score_percent),
                "weak_skills": weak_skills,
                "created_at": attempt.created_at.isoformat() if attempt.created_at else None,
            },
        }
    )


@ai_bp.route("/interview-prep/history", methods=["GET"])
@login_required
@role_required("student")
def interview_prep_history():
    raw_limit = request.args.get("limit", "20").strip()
    try:
        limit = max(1, min(int(raw_limit), 200))
    except ValueError:
        return jsonify({"status": "error", "message": "limit must be an integer."}), 400

    attempts = (
        InterviewPrepAttempt.query.filter_by(user_id=current_user.id)
        .order_by(InterviewPrepAttempt.created_at.desc(), InterviewPrepAttempt.id.desc())
        .limit(limit)
        .all()
    )

    entries = []
    for item in attempts:
        weak_skills = []
        if item.weak_skills_json:
            try:
                parsed = json.loads(item.weak_skills_json)
                weak_skills = _normalize_weak_skills(parsed)
            except json.JSONDecodeError:
                weak_skills = []

        entries.append(
            {
                "id": item.id,
                "target_role": item.target_role,
                "total_questions": item.total_questions,
                "correct_answers": item.correct_answers,
                "score_percent": float(item.score_percent),
                "weak_skills": weak_skills,
                "created_at": item.created_at.isoformat() if item.created_at else None,
            }
        )

    average_score = round(sum(entry["score_percent"] for entry in entries) / len(entries), 2) if entries else 0.0

    return jsonify(
        {
            "status": "ok",
            "attempts": entries,
            "summary": {
                "attempt_count": len(entries),
                "average_score": average_score,
                "best_score": max((entry["score_percent"] for entry in entries), default=0.0),
            },
        }
    )
