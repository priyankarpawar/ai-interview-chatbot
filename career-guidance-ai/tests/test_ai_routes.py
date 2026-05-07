import importlib.util
import os
from pathlib import Path
import tempfile
import unittest

from extensions import db
from models.application_model import JobApplication
from models.application_timeline_model import ApplicationTimelineEvent
from models.email_queue_model import EmailQueueItem
from models.interview_attempt_model import InterviewPrepAttempt
from models.job_model import Job
from models.learning_progress_model import LearningPathProgress
from models.student_model import StudentProfile
from models.user_model import User


ROOT_DIR = Path(__file__).resolve().parents[1]
APP_FILE = ROOT_DIR / "app.py"
os.environ["CAREER_GUIDANCE_AUTO_CREATE_APP"] = "0"


def _load_app_module():
    spec = importlib.util.spec_from_file_location("career_guidance_app_test", APP_FILE)
    if spec is None or spec.loader is None:
        raise RuntimeError("Unable to load app module for tests")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


APP_MODULE = _load_app_module()


class AIRoutesTests(unittest.TestCase):
    def setUp(self):
        handle = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        handle.close()
        self.db_path = handle.name
        db_uri = f"sqlite:///{Path(self.db_path).as_posix()}"

        class TestConfig:
            TESTING = True
            SECRET_KEY = "test-secret"
            SQLALCHEMY_DATABASE_URI = db_uri
            SQLALCHEMY_TRACK_MODIFICATIONS = False
            CSRF_ENABLED = False
            LOGIN_RATE_LIMIT_ATTEMPTS = 1000
            LOGIN_LOCKOUT_THRESHOLD = 1000
            MAIL_ENABLED = False
            ADMIN_NOTIFICATION_EMAIL = "admin@example.com"
            EMAIL_QUEUE_AUTORUN = False

        self.app = APP_MODULE.create_app(TestConfig)
        self.client = self.app.test_client()

        with self.app.app_context():
            db.drop_all()
            db.create_all()
            self.student_user_id = self._create_user("student@example.com", "student")
            self.admin_user_id = self._create_user("admin@example.com", "admin")
            db.session.commit()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()
        if os.path.exists(self.db_path):
            os.remove(self.db_path)

    def _create_user(self, email: str, role: str) -> int:
        user = User(name=email.split("@")[0], email=email, role=role)
        user.set_password("Password@123")
        db.session.add(user)
        db.session.flush()
        return user.id

    def _create_profile(self, user_id: int, preferred_role: str | None):
        profile = StudentProfile(
            user_id=user_id,
            education="B.Tech",
            branch="Computer Science",
            skills="Python, SQL, Flask",
            interests="Backend",
            experience_level="beginner",
            preferred_role=preferred_role,
            preferred_location="Bengaluru",
            preferred_work_mode="hybrid",
            preferred_company_type="Product",
            preferred_min_salary=50000,
        )
        db.session.add(profile)
        db.session.flush()
        return profile

    def _add_job(
        self,
        title: str,
        skills: str,
        min_salary: int,
        max_salary: int,
        exp: str = "beginner",
        location: str = "Bengaluru",
        work_mode: str = "hybrid",
        company_type: str = "Product",
    ):
        job = Job(
            job_title=title,
            required_skills=skills,
            min_salary=min_salary,
            max_salary=max_salary,
            experience_level=exp,
            location=location,
            work_mode=work_mode,
            company_type=company_type,
        )
        db.session.add(job)
        db.session.flush()
        return job

    def _login(self, email: str):
        response = self.client.post(
            "/login",
            data={"email": email, "password": "Password@123"},
            follow_redirects=False,
        )
        self.assertEqual(response.status_code, 302)

    def test_student_ai_routes_require_login(self):
        response = self.client.get("/ai/skill-gap", follow_redirects=False)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers.get("Location", ""))

    def test_student_ai_routes_reject_admin_role(self):
        self._login("admin@example.com")

        response = self.client.get("/ai/skill-gap", follow_redirects=False)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/jobs", response.headers.get("Location", ""))

    def test_skill_gap_returns_error_when_profile_missing(self):
        self._login("student@example.com")

        response = self.client.get("/ai/skill-gap")
        self.assertEqual(response.status_code, 400)
        payload = response.get_json()
        self.assertEqual(payload["status"], "error")
        self.assertIn("Complete profile", payload["message"])

    def test_skill_gap_returns_error_when_preferred_role_missing(self):
        with self.app.app_context():
            self._create_profile(self.student_user_id, preferred_role=None)
            self._add_job("Backend Developer", "Python, SQL", 40000, 60000)
            db.session.commit()

        self._login("student@example.com")

        response = self.client.get("/ai/skill-gap")
        self.assertEqual(response.status_code, 400)
        payload = response.get_json()
        self.assertEqual(payload["status"], "error")
        self.assertIn("Preferred role", payload["message"])

    def test_salary_prediction_returns_error_when_jobs_missing(self):
        with self.app.app_context():
            self._create_profile(self.student_user_id, preferred_role="Backend Developer")
            db.session.commit()

        self._login("student@example.com")

        response = self.client.get("/ai/salary-prediction")
        self.assertEqual(response.status_code, 400)
        payload = response.get_json()
        self.assertEqual(payload["status"], "error")
        self.assertIn("No job records", payload["message"])

    def test_ai_routes_return_expected_schema(self):
        with self.app.app_context():
            self._create_profile(self.student_user_id, preferred_role="Backend Developer")
            self._add_job("Backend Developer", "Python, Flask, SQL", 50000, 70000, "intermediate")
            self._add_job("Backend Developer", "Python, SQL", 45000, 65000, "beginner")
            self._add_job("Data Analyst", "Python, SQL, Power BI", 42000, 62000, "beginner", location="Pune")
            self._add_job("ML Engineer", "Python, SQL, Machine Learning", 70000, 100000, "advanced")
            self._add_job("Data Scientist", "Python, SQL, Statistics", 75000, 110000, "advanced")
            db.session.commit()

        self._login("student@example.com")

        skill_gap_response = self.client.get("/ai/skill-gap")
        self.assertEqual(skill_gap_response.status_code, 200)
        skill_gap_payload = skill_gap_response.get_json()
        for key in [
            "target_role",
            "resolution_mode",
            "current_skills",
            "required_skills",
            "matched_skills",
            "missing_skills",
            "readiness_score",
            "current_skill_proficiency",
            "proficiency_weighted_readiness",
        ]:
            self.assertIn(key, skill_gap_payload)

        recommendation_response = self.client.get("/ai/recommend/jobs?limit=3")
        self.assertEqual(recommendation_response.status_code, 200)
        recommendation_payload = recommendation_response.get_json()
        self.assertIn("recommendations", recommendation_payload)
        self.assertLessEqual(len(recommendation_payload["recommendations"]), 3)
        if recommendation_payload["recommendations"]:
            self.assertIn("preference_score", recommendation_payload["recommendations"][0])

        salary_response = self.client.get("/ai/salary-prediction")
        self.assertEqual(salary_response.status_code, 200)
        salary_payload = salary_response.get_json()
        for key in [
            "predicted_min",
            "predicted_max",
            "predicted_mid",
            "source",
            "context",
            "confidence_score",
            "confidence_label",
            "confidence_band",
            "feature_influence",
        ]:
            self.assertIn(key, salary_payload)

        learning_path_response = self.client.get("/ai/learning-path?weeks=4")
        self.assertEqual(learning_path_response.status_code, 200)
        learning_path_payload = learning_path_response.get_json()
        for key in ["target_role", "weeks_planned", "weekly_plan", "missing_skills", "progress_summary"]:
            self.assertIn(key, learning_path_payload)

        interview_prep_response = self.client.get("/ai/interview-prep?limit=6")
        self.assertEqual(interview_prep_response.status_code, 200)
        interview_prep_payload = interview_prep_response.get_json()
        for key in ["target_role", "questions", "question_count", "tips"]:
            self.assertIn(key, interview_prep_payload)

    def test_learning_progress_update_and_list(self):
        with self.app.app_context():
            self._create_profile(self.student_user_id, preferred_role="Backend Developer")
            self._add_job("Backend Developer", "Python, SQL, Flask, Docker", 50000, 70000)
            db.session.commit()

        self._login("student@example.com")

        learning_path_response = self.client.get("/ai/learning-path?weeks=2")
        self.assertEqual(learning_path_response.status_code, 200)
        payload = learning_path_response.get_json()

        activity_item = None
        for week in payload.get("weekly_plan", []):
            for activity_group in week.get("activities", []):
                items = activity_group.get("activity_items", [])
                if items:
                    activity_item = {
                        "target_role": payload["target_role"],
                        "week_number": week["week"],
                        "skill": activity_group["skill"],
                        "activity_hash": items[0]["activity_hash"],
                    }
                    break
            if activity_item:
                break

        self.assertIsNotNone(activity_item)

        update_response = self.client.post(
            "/ai/learning-path/progress",
            json={**activity_item, "is_completed": True},
        )
        self.assertEqual(update_response.status_code, 200)
        update_payload = update_response.get_json()
        self.assertEqual(update_payload["status"], "ok")
        self.assertTrue(update_payload["entry"]["is_completed"])

        list_response = self.client.get("/ai/learning-path/progress")
        self.assertEqual(list_response.status_code, 200)
        list_payload = list_response.get_json()
        self.assertGreaterEqual(list_payload["summary"]["completed_activities"], 1)

        with self.app.app_context():
            completed_count = (
                db.session.query(LearningPathProgress)
                .filter_by(user_id=self.student_user_id, is_completed=True)
                .count()
            )
            self.assertGreaterEqual(completed_count, 1)

    def test_interview_attempt_create_and_history(self):
        with self.app.app_context():
            self._create_profile(self.student_user_id, preferred_role="Backend Developer")
            self._add_job("Backend Developer", "Python, SQL, Flask, Docker", 50000, 70000)
            db.session.commit()

        self._login("student@example.com")

        create_response = self.client.post(
            "/ai/interview-prep/attempt",
            json={
                "target_role": "Backend Developer",
                "total_questions": 10,
                "correct_answers": 7,
                "weak_skills": ["sql", "flask"],
            },
        )
        self.assertEqual(create_response.status_code, 200)
        create_payload = create_response.get_json()
        self.assertEqual(create_payload["status"], "ok")
        self.assertEqual(create_payload["attempt"]["score_percent"], 70.0)

        history_response = self.client.get("/ai/interview-prep/history?limit=5")
        self.assertEqual(history_response.status_code, 200)
        history_payload = history_response.get_json()
        self.assertGreaterEqual(history_payload["summary"]["attempt_count"], 1)

        with self.app.app_context():
            attempts = db.session.query(InterviewPrepAttempt).filter_by(user_id=self.student_user_id).count()
            self.assertEqual(attempts, 1)

    def test_student_can_apply_to_job_and_duplicate_is_blocked(self):
        with self.app.app_context():
            self._create_profile(self.student_user_id, preferred_role="Backend Developer")
            job = self._add_job("Backend Developer", "Python, SQL", 40000, 60000)
            db.session.commit()
            job_id = job.id

        self._login("student@example.com")

        first = self.client.post(
            f"/student/jobs/{job_id}/apply",
            headers={"Accept": "application/json"},
            json={},
        )
        self.assertEqual(first.status_code, 200)
        first_payload = first.get_json()
        self.assertEqual(first_payload["status"], "ok")

        second = self.client.post(
            f"/student/jobs/{job_id}/apply",
            headers={"Accept": "application/json"},
            json={},
        )
        self.assertEqual(second.status_code, 409)
        second_payload = second.get_json()
        self.assertEqual(second_payload["status"], "error")

        with self.app.app_context():
            count = db.session.query(JobApplication).filter_by(job_id=job_id, student_id=self.student_user_id).count()
            self.assertEqual(count, 1)

            timeline_count = db.session.query(ApplicationTimelineEvent).filter_by(application_id=first_payload["application"]["id"]).count()
            self.assertGreaterEqual(timeline_count, 1)

            queued = db.session.query(EmailQueueItem).filter_by(status="pending").count()
            self.assertEqual(queued, 1)

    def test_recommendations_mark_already_applied(self):
        with self.app.app_context():
            self._create_profile(self.student_user_id, preferred_role="Backend Developer")
            target_job = self._add_job("Backend Developer", "Python, SQL", 40000, 60000)
            self._add_job("Backend Developer", "Python, Flask", 45000, 70000)
            db.session.flush()
            db.session.add(JobApplication(job_id=target_job.id, student_id=self.student_user_id, status="applied"))
            db.session.commit()

        self._login("student@example.com")

        response = self.client.get("/ai/recommend/jobs?limit=5")
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()

        self.assertTrue(any(item.get("already_applied") for item in payload["recommendations"]))

    def test_admin_can_see_application_in_manage_jobs_page(self):
        with self.app.app_context():
            student_email = db.session.get(User, self.student_user_id).email
            self._create_profile(self.student_user_id, preferred_role="Backend Developer")
            job = self._add_job("Backend Developer", "Python, SQL", 40000, 60000)
            db.session.add(JobApplication(job_id=job.id, student_id=self.student_user_id, status="applied"))
            db.session.commit()

        self._login("admin@example.com")
        response = self.client.get("/admin/jobs")
        self.assertEqual(response.status_code, 200)

        html = response.get_data(as_text=True)
        self.assertIn("Applications Received", html)
        self.assertIn("Backend Developer", html)
        self.assertIn(student_email, html)


if __name__ == "__main__":
    unittest.main()
